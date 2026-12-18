"""P5 (D-012): evidence library search index (FR-26), compliance results with evidence (FR-14, FR-15), review and OEM
confirmation (FR-16, FR-37). Additive; results are superseded, never deleted.

Revision ID: 0009
"""
from alembic import op

revision = "0009"
down_revision = "0008"


def upgrade():
    op.execute("""
ALTER TABLE document ADD COLUMN product_id uuid REFERENCES product(id);

CREATE TABLE evidence_chunk (
  id bigserial PRIMARY KEY,
  organization_id uuid NOT NULL REFERENCES organization(id),
  document_version_id uuid NOT NULL REFERENCES document_version(id),
  page integer NOT NULL CHECK (page >= 1), bbox jsonb, block_id text, table_id text,
  text text NOT NULL,
  tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
  index_version text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX evidence_chunk_tsv ON evidence_chunk USING gin (tsv);
CREATE INDEX evidence_chunk_version ON evidence_chunk (document_version_id);

CREATE TABLE compliance_result (
  id uuid PRIMARY KEY,
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid NOT NULL REFERENCES tender(id),
  requirement_id uuid NOT NULL REFERENCES requirement(id),
  subject_type text NOT NULL CHECK (subject_type IN ('product', 'solution', 'company')),
  subject_id uuid NOT NULL,
  status text NOT NULL CHECK (status IN ('compliant', 'partially_compliant', 'non_compliant', 'insufficient_evidence', 'not_applicable')),
  response_code text, remark text NOT NULL DEFAULT '', reasoning text,
  confidence numeric(4,3) NOT NULL, needs_review boolean NOT NULL DEFAULT true,
  review_status text NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending', 'approved', 'corrected', 'rejected')),
  reviewed_value jsonb, reviewed_by uuid REFERENCES app_user(id), reviewed_at timestamptz,
  oem_state text NOT NULL DEFAULT 'none' CHECK (oem_state IN ('none', 'pending', 'confirmed')),
  oem_document_version_id uuid REFERENCES document_version(id), oem_note text,
  is_superseded boolean NOT NULL DEFAULT false, run_id uuid NOT NULL,
  row_version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX compliance_result_tender ON compliance_result (tender_id, requirement_id) WHERE NOT is_superseded;

ALTER TABLE evidence_chunk ENABLE ROW LEVEL SECURITY;
ALTER TABLE compliance_result ENABLE ROW LEVEL SECURITY;
CREATE POLICY org_isolation ON evidence_chunk USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON compliance_result USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT SELECT, INSERT ON evidence_chunk TO tip_app;
    GRANT USAGE ON SEQUENCE evidence_chunk_id_seq TO tip_app;
    GRANT SELECT, INSERT, UPDATE ON compliance_result TO tip_app;
    GRANT UPDATE (product_id) ON document TO tip_app;
  END IF;
END $$;
""")


def downgrade():
    op.execute("DROP TABLE compliance_result; DROP TABLE evidence_chunk; ALTER TABLE document DROP COLUMN product_id;")
