"""P4-04 (D-010, FR-22): document versions supersede their predecessors' items; corrigendum amendments and the
requirements they touch. Additive; rows are never deleted.

Revision ID: 0007
"""
from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade():
    op.execute("""
ALTER TABLE requirement ADD COLUMN document_version_id uuid REFERENCES document_version(id),
  ADD COLUMN superseded_by_version uuid REFERENCES document_version(id);
UPDATE requirement r SET document_version_id = (SELECT e.document_version_id FROM evidence_ref e
  WHERE e.owner_type = 'requirement' AND e.owner_id = r.id ORDER BY e.id LIMIT 1) WHERE document_version_id IS NULL;
CREATE INDEX requirement_version ON requirement (document_version_id) WHERE NOT is_superseded;
ALTER TABLE checklist_item ADD COLUMN superseded_by_version uuid REFERENCES document_version(id);

CREATE TABLE amendment (
  id uuid PRIMARY KEY,
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid NOT NULL REFERENCES tender(id),
  document_version_id uuid NOT NULL REFERENCES document_version(id),
  kind text NOT NULL CHECK (kind IN ('clause_change', 'date_change', 'other')),
  payload jsonb NOT NULL,
  status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'acknowledged')),
  note text CHECK (char_length(note) <= 2000),
  acknowledged_by uuid REFERENCES app_user(id), acknowledged_at timestamptz,
  is_superseded boolean NOT NULL DEFAULT false, run_id uuid NOT NULL,
  row_version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX amendment_tender ON amendment (tender_id) WHERE NOT is_superseded;
CREATE TABLE amendment_link (
  amendment_id uuid NOT NULL REFERENCES amendment(id),
  requirement_id uuid NOT NULL REFERENCES requirement(id),
  organization_id uuid NOT NULL REFERENCES organization(id),
  basis text NOT NULL CHECK (basis IN ('text', 'clause', 'page_text', 'page')),
  score numeric(4,3) NOT NULL,
  PRIMARY KEY (amendment_id, requirement_id)
);
CREATE INDEX amendment_link_req ON amendment_link (requirement_id);
ALTER TABLE amendment ENABLE ROW LEVEL SECURITY;
ALTER TABLE amendment_link ENABLE ROW LEVEL SECURITY;
CREATE POLICY org_isolation ON amendment USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON amendment_link USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT UPDATE (is_superseded, superseded_by_version) ON checklist_item TO tip_app;
    GRANT SELECT, INSERT ON amendment TO tip_app;
    GRANT UPDATE (status, note, acknowledged_by, acknowledged_at, is_superseded, row_version) ON amendment TO tip_app;
    GRANT SELECT, INSERT, DELETE ON amendment_link TO tip_app;
  END IF;
END $$;
""")


def downgrade():
    op.execute("""
DROP TABLE amendment_link; DROP TABLE amendment;
ALTER TABLE checklist_item DROP COLUMN superseded_by_version;
DROP INDEX IF EXISTS requirement_version;
ALTER TABLE requirement DROP COLUMN superseded_by_version, DROP COLUMN document_version_id;
""")
