"""D-016 and D-017: the AI provider an organisation chooses (key stored encrypted, write-only), the upload fast lane
(document type detected by code, tender facts from the GeM bid, one AI summary per document), and sign-in with
self sign-up, Google and a mobile one-time code. Adds the triage_document job type.

Revision ID: 0012
"""
from alembic import op

revision = "0012"
down_revision = "0011"
TYPES = ("'parse_document','extract_requirements','reconcile_requirements','assess_eligibility','index_documents',"
         "'map_compliance','generate_checklist','evaluate_pack'")


def upgrade():
    op.execute(f"""
ALTER TABLE job DROP CONSTRAINT IF EXISTS job_job_type_check;
ALTER TABLE job ADD CONSTRAINT job_job_type_check CHECK (job_type IN ({TYPES},'triage_document'));

CREATE TABLE ai_setting (
  organization_id uuid PRIMARY KEY REFERENCES organization(id),
  provider text NOT NULL DEFAULT 'ollama' CHECK (provider IN ('ollama', 'sarvam', 'groq', 'gemini', 'openai_compatible')),
  base_url text CHECK (char_length(base_url) <= 300),
  model text NOT NULL CHECK (char_length(model) BETWEEN 1 AND 200),
  api_key_enc text,
  key_hint text,
  use_for_extraction boolean NOT NULL DEFAULT true,
  use_for_summaries boolean NOT NULL DEFAULT true,
  use_for_compliance boolean NOT NULL DEFAULT false,
  parallel integer NOT NULL DEFAULT 4 CHECK (parallel BETWEEN 1 AND 16),
  updated_by uuid REFERENCES app_user(id),
  updated_at timestamptz NOT NULL DEFAULT now(),
  row_version integer NOT NULL DEFAULT 1
);

CREATE TABLE document_summary (
  document_version_id uuid PRIMARY KEY REFERENCES document_version(id),
  organization_id uuid NOT NULL REFERENCES organization(id),
  payload jsonb NOT NULL,
  run_id uuid,
  created_at timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE document ADD COLUMN type_source text NOT NULL DEFAULT 'user' CHECK (type_source IN ('user', 'detected', 'pending'));
ALTER TABLE tender ADD COLUMN title_auto boolean NOT NULL DEFAULT false;

ALTER TABLE app_user ALTER COLUMN password_hash DROP NOT NULL;
ALTER TABLE app_user ADD COLUMN phone text CHECK (phone ~ '^[+][0-9]{{8,15}}$'),
                     ADD COLUMN phone_verified_at timestamptz,
                     ADD COLUMN google_sub text;
CREATE UNIQUE INDEX app_user_google ON app_user (google_sub) WHERE google_sub IS NOT NULL;
ALTER TABLE user_session ADD COLUMN mfa_passed boolean NOT NULL DEFAULT true;

CREATE TABLE otp_challenge (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  user_id uuid NOT NULL REFERENCES app_user(id),
  purpose text NOT NULL CHECK (purpose IN ('login', 'enroll')),
  phone text NOT NULL,
  code_hash text NOT NULL,
  attempts integer NOT NULL DEFAULT 0,
  sends integer NOT NULL DEFAULT 1,
  last_sent_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL,
  consumed_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- Session lookup now says whether the second step was passed.
DROP FUNCTION auth_session(text);
CREATE FUNCTION auth_session(p_hash text) RETURNS TABLE (user_id uuid, organization_id uuid, mfa_passed boolean)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
$$ SELECT s.user_id, s.organization_id, s.mfa_passed FROM user_session s JOIN app_user u ON u.id = s.user_id
   WHERE s.token_hash = p_hash AND s.expires_at > now() AND u.is_active $$;
-- Before sign-in the organisation is not known: a challenge names it.
CREATE FUNCTION auth_challenge_org(p_id text) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
$$ SELECT organization_id FROM otp_challenge WHERE id::text = p_id AND consumed_at IS NULL AND expires_at > now() $$;
-- Self sign-up joins the deployment's organisation: the one named, or the only one there is.
CREATE FUNCTION signup_org(p_id text) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
$$ SELECT CASE WHEN p_id IS NOT NULL THEN (SELECT id FROM organization WHERE id::text = p_id)
               WHEN (SELECT count(*) FROM organization) = 1 THEN (SELECT id FROM organization LIMIT 1) END $$;
CREATE FUNCTION auth_user_by_google(p_sub text) RETURNS TABLE (id uuid, organization_id uuid, is_active boolean)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
$$ SELECT id, organization_id, is_active FROM app_user WHERE google_sub = p_sub $$;

ALTER TABLE ai_setting ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_summary ENABLE ROW LEVEL SECURITY;
ALTER TABLE otp_challenge ENABLE ROW LEVEL SECURITY;
CREATE POLICY org_isolation ON ai_setting USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON document_summary USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON otp_challenge USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT SELECT, INSERT, UPDATE ON ai_setting, document_summary, otp_challenge TO tip_app;
    GRANT UPDATE (doc_type, type_source) ON document TO tip_app;
    GRANT UPDATE (phone, phone_verified_at, google_sub) ON app_user TO tip_app;
    GRANT UPDATE (mfa_passed) ON user_session TO tip_app;
    GRANT EXECUTE ON FUNCTION auth_session(text), auth_challenge_org(text), signup_org(text), auth_user_by_google(text) TO tip_app;
  END IF;
END $$;
""")


def downgrade():
    op.execute(f"""
DROP FUNCTION IF EXISTS auth_challenge_org(text), signup_org(text), auth_user_by_google(text);
DROP FUNCTION auth_session(text);
CREATE FUNCTION auth_session(p_hash text) RETURNS TABLE (user_id uuid, organization_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
$$ SELECT s.user_id, s.organization_id FROM user_session s JOIN app_user u ON u.id = s.user_id
   WHERE s.token_hash = p_hash AND s.expires_at > now() AND u.is_active $$;
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT EXECUTE ON FUNCTION auth_session(text) TO tip_app;
  END IF;
END $$;
DROP TABLE otp_challenge; DROP TABLE document_summary; DROP TABLE ai_setting;
ALTER TABLE user_session DROP COLUMN mfa_passed;
DROP INDEX app_user_google;
ALTER TABLE app_user DROP COLUMN google_sub, DROP COLUMN phone_verified_at, DROP COLUMN phone;
ALTER TABLE tender DROP COLUMN title_auto;
ALTER TABLE document DROP COLUMN type_source;
ALTER TABLE job DROP CONSTRAINT IF EXISTS job_job_type_check;
ALTER TABLE job ADD CONSTRAINT job_job_type_check CHECK (job_type IN ({TYPES}));""")
