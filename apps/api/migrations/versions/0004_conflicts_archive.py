"""P4-02 (D-006): conflicts from a newer check supersede open ones from an older check; who resolved a conflict;
archived tenders. Additive only; rows are never deleted.

Revision ID: 0004
"""
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade():
    op.execute("""
ALTER TABLE conflict ADD COLUMN is_superseded boolean NOT NULL DEFAULT false, ADD COLUMN run_id uuid,
  ADD COLUMN resolved_by uuid REFERENCES app_user(id), ADD COLUMN resolved_at timestamptz;
ALTER TABLE tender ADD COLUMN archived_at timestamptz;
""")


def downgrade():
    op.execute("""
ALTER TABLE conflict DROP COLUMN is_superseded, DROP COLUMN run_id, DROP COLUMN resolved_by, DROP COLUMN resolved_at;
ALTER TABLE tender DROP COLUMN archived_at;
""")
