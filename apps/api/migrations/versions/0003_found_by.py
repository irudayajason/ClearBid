"""P4-01 (D-005): which extractors found a requirement (rules, model, gem_fields). Additive and nullable.

Revision ID: 0003
"""
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    op.execute("ALTER TABLE requirement ADD COLUMN found_by jsonb")


def downgrade():
    op.execute("ALTER TABLE requirement DROP COLUMN found_by")
