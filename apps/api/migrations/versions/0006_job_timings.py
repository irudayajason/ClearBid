"""D-008: when a job started running and when it finished, for the timings shown in the portal. Additive.

Revision ID: 0006
"""
from alembic import op

revision = "0006"
down_revision = "0005"


def upgrade():
    op.execute("""
ALTER TABLE job ADD COLUMN started_at timestamptz, ADD COLUMN finished_at timestamptz;
-- Earlier jobs: take the times from the run manifest of their latest result.
UPDATE job j SET started_at = (r.payload->'manifest'->>'started_at')::timestamptz,
                 finished_at = (r.payload->'manifest'->>'finished_at')::timestamptz
  FROM (SELECT DISTINCT ON (job_id) job_id, payload FROM job_result ORDER BY job_id, attempt DESC) r
 WHERE r.job_id = j.id AND j.state IN ('succeeded', 'failed');
""")


def downgrade():
    op.execute("ALTER TABLE job DROP COLUMN started_at, DROP COLUMN finished_at;")
