"""P6a (D-011): tender lifecycle transitions (Document 07 section 4), company evidence records with facts and validity
(FR-26, used by the eligibility check FR-27), and recorded go/no-go decisions with their snapshot (FR-28).
Decisions and transitions are append-only.

Revision ID: 0008
"""
from alembic import op

revision = "0008"
down_revision = "0007"


def upgrade():
    op.execute("""
CREATE TABLE tender_transition (
  id bigserial PRIMARY KEY,
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid NOT NULL REFERENCES tender(id),
  from_state text NOT NULL, to_state text NOT NULL,
  reason text CHECK (char_length(reason) <= 2000), portal_reference text CHECK (char_length(portal_reference) <= 200),
  actor_id uuid REFERENCES app_user(id),
  at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX tender_transition_tender ON tender_transition (tender_id, id);

CREATE TABLE product (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  name text NOT NULL CHECK (char_length(name) <= 200), oem text CHECK (char_length(oem) <= 200), model text CHECK (char_length(model) <= 200),
  category text CHECK (char_length(category) <= 100), notes text CHECK (char_length(notes) <= 2000),
  is_active boolean NOT NULL DEFAULT true, row_version integer NOT NULL DEFAULT 1,
  created_by uuid REFERENCES app_user(id), created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX product_name ON product (organization_id, lower(name), lower(coalesce(model, '')));

CREATE TABLE company_evidence (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  kind text NOT NULL CHECK (kind IN ('turnover', 'net_worth', 'incorporation', 'registration', 'certification', 'purchase_order',
    'completion_certificate', 'employee_count', 'financial_statement', 'other')),
  title text NOT NULL CHECK (char_length(title) <= 300),
  fact jsonb NOT NULL DEFAULT '{}',
  document_version_id uuid REFERENCES document_version(id), page integer CHECK (page >= 1),
  valid_from date, valid_to date,
  tags text[] NOT NULL DEFAULT '{}',
  product_id uuid REFERENCES product(id),
  is_active boolean NOT NULL DEFAULT true,
  row_version integer NOT NULL DEFAULT 1,
  created_by uuid REFERENCES app_user(id), created_at timestamptz NOT NULL DEFAULT now(),
  updated_by uuid REFERENCES app_user(id), updated_at timestamptz
);
CREATE INDEX company_evidence_kind ON company_evidence (kind, valid_to) WHERE is_active;

CREATE TABLE decision (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid NOT NULL REFERENCES tender(id),
  decision text NOT NULL CHECK (decision IN ('go', 'no_go')),
  rationale text NOT NULL CHECK (char_length(rationale) BETWEEN 1 AND 4000),
  override_reason text CHECK (char_length(override_reason) <= 2000),
  decided_by uuid NOT NULL REFERENCES app_user(id),
  decided_at timestamptz NOT NULL DEFAULT now(),
  snapshot jsonb NOT NULL
);
CREATE INDEX decision_tender ON decision (tender_id, decided_at);
CREATE TRIGGER decision_immutable BEFORE UPDATE OR DELETE ON decision FOR EACH ROW EXECUTE FUNCTION forbid_change();
CREATE TRIGGER transition_immutable BEFORE UPDATE OR DELETE ON tender_transition FOR EACH ROW EXECUTE FUNCTION forbid_change();

ALTER TABLE tender_transition ENABLE ROW LEVEL SECURITY;
ALTER TABLE company_evidence ENABLE ROW LEVEL SECURITY;
ALTER TABLE product ENABLE ROW LEVEL SECURITY;
ALTER TABLE decision ENABLE ROW LEVEL SECURITY;
CREATE POLICY org_isolation ON tender_transition USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON company_evidence USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON product USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON decision USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT SELECT, INSERT ON tender_transition, decision TO tip_app;
    GRANT USAGE ON SEQUENCE tender_transition_id_seq TO tip_app;
    GRANT SELECT, INSERT, UPDATE ON company_evidence, product TO tip_app;
  END IF;
END $$;
""")


def downgrade():
    op.execute("DROP TABLE decision; DROP TABLE company_evidence; DROP TABLE product; DROP TABLE tender_transition;")
