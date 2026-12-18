"""P4-03 (D-007): the bid checklist (FR-31) with status and owner (FR-32). Additive; rows are never deleted.

Revision ID: 0005
"""
from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade():
    op.execute("""
CREATE TABLE checklist_item (
  id uuid PRIMARY KEY,
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid NOT NULL REFERENCES tender(id),
  document_version_id uuid NOT NULL REFERENCES document_version(id),
  grp text NOT NULL CHECK (grp IN ('bid_documents', 'eligibility_proof', 'money')),
  name text NOT NULL, serial text, form_ref text, for_requirement text,
  status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'in_progress', 'done', 'not_applicable')),
  owner text CHECK (char_length(owner) <= 100), note text,
  order_key text, payload jsonb NOT NULL,
  is_superseded boolean NOT NULL DEFAULT false, run_id uuid NOT NULL,
  row_version integer NOT NULL DEFAULT 1,
  updated_by uuid REFERENCES app_user(id), updated_at timestamptz, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX checklist_item_tender ON checklist_item (tender_id) WHERE NOT is_superseded;
ALTER TABLE checklist_item ENABLE ROW LEVEL SECURITY;
CREATE POLICY org_isolation ON checklist_item USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT SELECT, INSERT ON checklist_item TO tip_app;
    GRANT UPDATE (status, owner, note, row_version, updated_by, updated_at, is_superseded) ON checklist_item TO tip_app;
  END IF;
END $$;
""")


def downgrade():
    op.execute("DROP TABLE checklist_item;")
