"""P7 (D-014): feedback triage, the regression set built from reviewer corrections, and versioned intelligence packs
with a gate and rollback (FR-43, FR-45). Adds the evaluate_pack job type.

Revision ID: 0011
"""
from alembic import op

revision = "0011"
down_revision = "0010"
TYPES = "'parse_document','extract_requirements','reconcile_requirements','assess_eligibility','index_documents','map_compliance','generate_checklist'"


def upgrade():
    op.execute(f"""
ALTER TABLE job DROP CONSTRAINT IF EXISTS job_job_type_check;
ALTER TABLE job ADD CONSTRAINT job_job_type_check CHECK (job_type IN ({TYPES},'evaluate_pack'));

CREATE TABLE feedback_triage (
  feedback_id uuid PRIMARY KEY REFERENCES feedback(id),
  organization_id uuid NOT NULL REFERENCES organization(id),
  state text NOT NULL DEFAULT 'new' CHECK (state IN ('new', 'regression', 'dismissed')),
  note text CHECK (char_length(note) <= 2000),
  triaged_by uuid REFERENCES app_user(id), triaged_at timestamptz,
  row_version integer NOT NULL DEFAULT 1
);

CREATE TABLE regression_case (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  feedback_id uuid REFERENCES feedback(id),
  document_version_id uuid NOT NULL REFERENCES document_version(id),
  page integer NOT NULL CHECK (page >= 1),
  quote text NOT NULL,
  expected jsonb NOT NULL,
  is_active boolean NOT NULL DEFAULT true,
  created_by uuid REFERENCES app_user(id), created_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX regression_case_feedback ON regression_case (feedback_id) WHERE feedback_id IS NOT NULL;

CREATE TABLE intelligence_pack (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  version text NOT NULL CHECK (version ~ '^[0-9]+[.][0-9]+[.][0-9]+$'),
  settings jsonb NOT NULL,
  notes text CHECK (char_length(notes) <= 2000),
  state text NOT NULL DEFAULT 'draft' CHECK (state IN ('draft', 'active', 'retired')),
  gate jsonb, evaluated_at timestamptz, evaluation_job_id uuid,
  created_by uuid REFERENCES app_user(id), created_at timestamptz NOT NULL DEFAULT now(),
  activated_by uuid REFERENCES app_user(id), activated_at timestamptz,
  UNIQUE (organization_id, version)
);
CREATE UNIQUE INDEX intelligence_pack_active ON intelligence_pack (organization_id) WHERE state = 'active';

ALTER TABLE feedback_triage ENABLE ROW LEVEL SECURITY;
ALTER TABLE regression_case ENABLE ROW LEVEL SECURITY;
ALTER TABLE intelligence_pack ENABLE ROW LEVEL SECURITY;
CREATE POLICY org_isolation ON feedback_triage USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON regression_case USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON intelligence_pack USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT SELECT ON feedback TO tip_app;
    GRANT SELECT, INSERT, UPDATE ON feedback_triage, regression_case, intelligence_pack TO tip_app;
  END IF;
END $$;
""")


def downgrade():
    op.execute(f"""DROP TABLE intelligence_pack; DROP TABLE regression_case; DROP TABLE feedback_triage;
ALTER TABLE job DROP CONSTRAINT IF EXISTS job_job_type_check; ALTER TABLE job ADD CONSTRAINT job_job_type_check CHECK (job_type IN ({TYPES}));""")
