"""P6b (D-013): tasks and their history (FR-20, Document 07 section 6), user administration grants (FR-19), retention
requests for closed tenders (FR-21). Task history and decisions on retention are append-only.

Revision ID: 0010
"""
from alembic import op

revision = "0010"
down_revision = "0009"


def upgrade():
    op.execute("""
CREATE TABLE task (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid NOT NULL REFERENCES tender(id),
  title text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 500),
  item_type text NOT NULL DEFAULT 'none' CHECK (item_type IN ('none', 'requirement', 'checklist_item', 'compliance_result', 'document')),
  item_id uuid,
  assignee_id uuid NOT NULL REFERENCES app_user(id),
  created_by uuid NOT NULL REFERENCES app_user(id),
  due_at timestamptz,
  state text NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'in_progress', 'submitted', 'approved', 'rejected', 'reopened', 'cancelled')),
  note text CHECK (char_length(note) <= 2000),
  row_version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX task_assignee ON task (assignee_id, state);
CREATE INDEX task_tender ON task (tender_id, state);

CREATE TABLE task_event (
  id bigserial PRIMARY KEY,
  organization_id uuid NOT NULL REFERENCES organization(id),
  task_id uuid NOT NULL REFERENCES task(id),
  from_state text, to_state text NOT NULL,
  actor_id uuid NOT NULL REFERENCES app_user(id),
  comment text CHECK (char_length(comment) <= 2000),
  at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX task_event_task ON task_event (task_id, id);
CREATE TRIGGER task_event_immutable BEFORE UPDATE OR DELETE ON task_event FOR EACH ROW EXECUTE FUNCTION forbid_change();

CREATE TABLE retention_request (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  tender_id uuid NOT NULL REFERENCES tender(id),
  reason text NOT NULL CHECK (char_length(reason) BETWEEN 1 AND 2000),
  requested_by uuid NOT NULL REFERENCES app_user(id), requested_at timestamptz NOT NULL DEFAULT now(),
  state text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'approved', 'rejected')),
  decided_by uuid REFERENCES app_user(id), decided_at timestamptz, decision_note text CHECK (char_length(decision_note) <= 2000)
);
ALTER TABLE tender ADD COLUMN purged_at timestamptz;

ALTER TABLE task ENABLE ROW LEVEL SECURITY;
ALTER TABLE task_event ENABLE ROW LEVEL SECURITY;
ALTER TABLE retention_request ENABLE ROW LEVEL SECURITY;
CREATE POLICY org_isolation ON task USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON task_event USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE POLICY org_isolation ON retention_request USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT SELECT, INSERT, UPDATE ON task, retention_request TO tip_app;
    GRANT SELECT, INSERT ON task_event TO tip_app;
    GRANT USAGE ON SEQUENCE task_event_id_seq TO tip_app;
    GRANT UPDATE (display_name, department, is_active, password_hash) ON app_user TO tip_app;
    GRANT DELETE ON user_role TO tip_app;
    GRANT DELETE ON canonical_document TO tip_app;
  END IF;
END $$;
""")


def downgrade():
    op.execute("""ALTER TABLE tender DROP COLUMN purged_at; DROP TABLE retention_request; DROP TABLE task_event; DROP TABLE task;""")
