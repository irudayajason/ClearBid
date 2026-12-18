"""P2 foundation: identity, tenders, documents, jobs, results, audit. Row-Level Security on client data.

The migration runs as the owner role. The application connects as tip_app, which owns nothing, has no
BYPASSRLS, and therefore sees only rows of the organisation set in app.org_id for the transaction.

Revision ID: 0001
"""
from alembic import op

revision = "0001"
down_revision = None

ORG_TABLES = ["app_user", "tender", "document", "document_version", "canonical_document", "job", "job_result",
              "requirement", "evidence_ref", "conflict", "audit_event"]

UP = r"""
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

CREATE FUNCTION current_org() RETURNS uuid LANGUAGE sql STABLE AS
$$ SELECT nullif(current_setting('app.org_id', true), '')::uuid $$;

CREATE TABLE organization (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  name text NOT NULL UNIQUE,
  settings jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE role (code text PRIMARY KEY, label text NOT NULL);
INSERT INTO role VALUES ('bid_desk','Bid Desk'),('sales','Sales'),('presales','Pre-Sales'),('finance','Finance'),
  ('commercial','Commercial'),('manager','Manager'),('admin','Administrator'),('ai_steward','AI Steward'),('viewer','Viewer');

CREATE TABLE app_user (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  email text NOT NULL,
  display_name text NOT NULL,
  password_hash text NOT NULL,
  department text,
  is_active boolean NOT NULL DEFAULT true,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX app_user_email ON app_user (organization_id, lower(email));
CREATE UNIQUE INDEX app_user_email_global ON app_user (lower(email));   -- login by email alone in R1 (ADR-014)

CREATE TABLE user_role (
  user_id uuid NOT NULL REFERENCES app_user(id),
  role_code text NOT NULL REFERENCES role(code),
  PRIMARY KEY (user_id, role_code)
);

CREATE TABLE user_session (
  token_hash text PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES app_user(id),
  organization_id uuid NOT NULL REFERENCES organization(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL
);

CREATE TABLE worker (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  name text NOT NULL UNIQUE,
  token_hash text NOT NULL UNIQUE,
  capabilities text[] NOT NULL DEFAULT '{}',
  last_seen_at timestamptz
);

CREATE TABLE tender (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  reference text, title text NOT NULL, buyer text,
  portal text NOT NULL DEFAULT 'other' CHECK (portal IN ('gem','buyer_site','other')),
  state text NOT NULL DEFAULT 'draft' CHECK (state IN ('draft','processing','analysis_ready','go_no_go_pending','no_go',
    'in_preparation','final_review','ready_to_submit','submitted','won','lost','withdrawn','cancelled')),
  prebid_at timestamptz, submission_at timestamptz, opening_at timestamptz,
  row_version integer NOT NULL DEFAULT 1,
  created_by uuid REFERENCES app_user(id),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX tender_ref ON tender (organization_id, reference) WHERE reference IS NOT NULL;
CREATE INDEX tender_state ON tender (state, submission_at);

CREATE TABLE document (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid REFERENCES tender(id),
  doc_type text NOT NULL CHECK (doc_type IN ('bid_document','rfp','annexure','prebid_reply','corrigendum','commercial_template',
    'product_document','company_document','oem_confirmation','other')),
  display_name text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX document_tender ON document (tender_id);

CREATE TABLE document_version (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  document_id uuid NOT NULL REFERENCES document(id),
  version_no integer NOT NULL CHECK (version_no >= 1),
  filename text NOT NULL,
  sha256 text NOT NULL CHECK (sha256 ~ '^[a-f0-9]{64}$'),
  storage_key text NOT NULL,
  mime_type text NOT NULL,
  size_bytes bigint NOT NULL CHECK (size_bytes > 0),
  supersedes_version_id uuid REFERENCES document_version(id),
  effective_at timestamptz, source_url text,
  uploaded_by uuid REFERENCES app_user(id),
  uploaded_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (document_id, version_no)
);
CREATE INDEX document_version_sha ON document_version (sha256);

CREATE TABLE canonical_document (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  document_version_id uuid NOT NULL REFERENCES document_version(id),
  schema_version text NOT NULL, parser_name text NOT NULL, parser_version text NOT NULL,
  payload jsonb NOT NULL,
  coverage jsonb NOT NULL,
  run_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (document_version_id, parser_name, parser_version)
);

CREATE TABLE job (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid REFERENCES tender(id),
  job_type text NOT NULL CHECK (job_type IN ('parse_document','extract_requirements','reconcile_requirements','assess_eligibility',
    'index_documents','map_compliance','generate_checklist')),
  state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','leased','running','succeeded','failed','cancelled')),
  attempt integer NOT NULL DEFAULT 0, max_attempts integer NOT NULL DEFAULT 3,
  input jsonb NOT NULL DEFAULT '{}', checkpoint jsonb,
  stage text, progress numeric(5,4) NOT NULL DEFAULT 0, message text,
  lease_owner text, lease_expires_at timestamptz,
  idempotency_key text NOT NULL,
  pack_version text NOT NULL DEFAULT '0.1.0', schema_version text NOT NULL DEFAULT '1.0.0',
  error jsonb,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, idempotency_key)
);
CREATE INDEX job_queued ON job (created_at) WHERE state = 'queued';

CREATE TABLE job_result (
  job_id uuid NOT NULL REFERENCES job(id),
  attempt integer NOT NULL,
  organization_id uuid NOT NULL REFERENCES organization(id),
  outcome text NOT NULL,
  payload jsonb NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (job_id, attempt)
);

CREATE TABLE requirement (
  id uuid PRIMARY KEY,
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid NOT NULL REFERENCES tender(id),
  category text NOT NULL, subcategory text, attribute text, text text NOT NULL,
  normalized jsonb, modality text NOT NULL, disqualifying boolean NOT NULL DEFAULT false, marks numeric,
  proof_required jsonb NOT NULL DEFAULT '[]', response_scheme text, order_key text,
  confidence numeric(4,3) NOT NULL, needs_review boolean NOT NULL DEFAULT true,
  review_status text NOT NULL DEFAULT 'pending', reviewed_value jsonb, is_superseded boolean NOT NULL DEFAULT false,
  run_id uuid NOT NULL, row_version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX requirement_tender ON requirement (tender_id, category);

CREATE TABLE evidence_ref (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  owner_type text NOT NULL, owner_id uuid NOT NULL,
  document_version_id uuid NOT NULL REFERENCES document_version(id),
  page integer NOT NULL CHECK (page >= 1), bbox jsonb, block_id text, table_id text, row_no integer,
  quote text NOT NULL, verification text NOT NULL
);
CREATE INDEX evidence_owner ON evidence_ref (owner_type, owner_id);

CREATE TABLE conflict (
  id uuid PRIMARY KEY,
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid NOT NULL REFERENCES tender(id),
  attribute text NOT NULL, severity text NOT NULL, status text NOT NULL, payload jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE audit_event (
  id bigserial PRIMARY KEY,
  organization_id uuid NOT NULL REFERENCES organization(id),
  occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  actor_type text NOT NULL CHECK (actor_type IN ('user','worker','system')),
  actor_id text NOT NULL,
  action text NOT NULL, entity_type text NOT NULL, entity_id text NOT NULL,
  before jsonb, after jsonb, trace_id text,
  prev_hash text NOT NULL, hash text NOT NULL
);
CREATE INDEX audit_entity ON audit_event (entity_type, entity_id);

-- Hash chain per organisation. The advisory lock serialises writers so the chain cannot fork.
CREATE FUNCTION audit_chain() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  PERFORM pg_advisory_xact_lock(hashtextextended(NEW.organization_id::text, 7));
  SELECT coalesce((SELECT hash FROM audit_event WHERE organization_id = NEW.organization_id ORDER BY id DESC LIMIT 1),
                  repeat('0', 64)) INTO NEW.prev_hash;
  NEW.hash := encode(digest(NEW.prev_hash || '|' || NEW.organization_id || '|' || NEW.occurred_at || '|' || NEW.actor_type || '|' ||
    NEW.actor_id || '|' || NEW.action || '|' || NEW.entity_type || '|' || NEW.entity_id || '|' ||
    coalesce(NEW.before::text, '') || '|' || coalesce(NEW.after::text, ''), 'sha256'), 'hex');
  RETURN NEW;
END $$;
CREATE TRIGGER audit_chain BEFORE INSERT ON audit_event FOR EACH ROW EXECUTE FUNCTION audit_chain();

-- Append-only and immutable records.
CREATE FUNCTION forbid_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'E_IMMUTABLE: % rows cannot be changed or deleted', TG_TABLE_NAME USING ERRCODE = 'P0001'; END $$;
CREATE TRIGGER audit_immutable BEFORE UPDATE OR DELETE ON audit_event FOR EACH ROW EXECUTE FUNCTION forbid_change();
CREATE TRIGGER version_immutable BEFORE UPDATE OR DELETE ON document_version FOR EACH ROW EXECUTE FUNCTION forbid_change();
CREATE TRIGGER result_immutable BEFORE UPDATE OR DELETE ON job_result FOR EACH ROW EXECUTE FUNCTION forbid_change();

-- Lookups that must work before the organisation is known (login, session, worker token).
CREATE FUNCTION auth_user_by_email(p_email text) RETURNS TABLE (id uuid, organization_id uuid, password_hash text, is_active boolean)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
$$ SELECT id, organization_id, password_hash, is_active FROM app_user WHERE lower(email) = lower(p_email) $$;
CREATE FUNCTION auth_session(p_hash text) RETURNS TABLE (user_id uuid, organization_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
$$ SELECT s.user_id, s.organization_id FROM user_session s JOIN app_user u ON u.id = s.user_id
   WHERE s.token_hash = p_hash AND s.expires_at > now() AND u.is_active $$;
CREATE FUNCTION auth_worker(p_hash text) RETURNS TABLE (id uuid, organization_id uuid, name text, capabilities text[])
LANGUAGE sql SECURITY DEFINER SET search_path = public AS
$$ UPDATE worker SET last_seen_at = now() WHERE token_hash = p_hash RETURNING id, organization_id, name, capabilities $$;
"""


def upgrade():
    op.execute(UP)
    # Not FORCE: the owner (migrations, SECURITY DEFINER lookups) is trusted; tip_app is always subject to RLS.
    for t in ORG_TABLES:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"CREATE POLICY org_isolation ON {t} USING (organization_id = current_org()) "
                   f"WITH CHECK (organization_id = current_org());")
    op.execute("ALTER TABLE user_role ENABLE ROW LEVEL SECURITY;"
               "CREATE POLICY org_isolation ON user_role USING (EXISTS (SELECT 1 FROM app_user u WHERE u.id = user_id));")
    # Grants: tip_app is created by deploy/db-init (password from the environment, never in git).
    op.execute("""
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT USAGE ON SCHEMA public TO tip_app;
    GRANT SELECT ON organization, role TO tip_app;
    GRANT SELECT, INSERT ON app_user, user_role, tender, document, document_version, canonical_document, job_result,
      requirement, evidence_ref, conflict TO tip_app;
    GRANT UPDATE ON tender, requirement, conflict TO tip_app;
    GRANT SELECT, INSERT, UPDATE ON job TO tip_app;
    GRANT SELECT, INSERT, DELETE ON user_session TO tip_app;
    GRANT SELECT, INSERT ON audit_event TO tip_app;
    GRANT USAGE ON SEQUENCE audit_event_id_seq TO tip_app;
    GRANT EXECUTE ON FUNCTION auth_user_by_email(text), auth_session(text), auth_worker(text), current_org() TO tip_app;
  END IF;
END $$;""")


def downgrade():
    op.execute("""
DROP TABLE IF EXISTS audit_event, conflict, evidence_ref, requirement, job_result, job, canonical_document,
  document_version, document, tender, worker, user_session, user_role, app_user, role, organization CASCADE;
DROP FUNCTION IF EXISTS audit_chain, forbid_change, auth_user_by_email, auth_session, auth_worker, current_org CASCADE;
""")
