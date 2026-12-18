"""P3-03 review service: reviewer fields on requirement, append-only feedback (Doc 06 section 3, FR-16, FR-43).

Additive only. The original machine values (text, normalized, sources) are never updated by a review; the reviewed
value lives beside them in requirement.reviewed_value.

Revision ID: 0002
"""
from alembic import op

revision = "0002"
down_revision = "0001"

UP = r"""
ALTER TABLE requirement ADD COLUMN reviewed_by uuid REFERENCES app_user(id), ADD COLUMN reviewed_at timestamptz;
ALTER TABLE requirement ADD CONSTRAINT requirement_review_status
  CHECK (review_status IN ('pending', 'approved', 'corrected', 'rejected'));

CREATE TABLE feedback (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id uuid NOT NULL REFERENCES organization(id),
  target_type text NOT NULL CHECK (target_type IN ('requirement', 'compliance_result', 'table', 'conflict')),
  target_id uuid NOT NULL,
  action text NOT NULL CHECK (action IN ('approve', 'correct', 'reject', 'add_missing')),
  before jsonb, after jsonb,
  reason_code text NOT NULL CHECK (reason_code IN ('none', 'wrong_value', 'wrong_category', 'missed_item', 'false_item',
    'bad_evidence', 'parse_error', 'ocr_error', 'other')),
  comment text,
  reviewer_id uuid NOT NULL REFERENCES app_user(id),
  run_id uuid,
  share_scope text NOT NULL DEFAULT 'organization' CHECK (share_scope IN ('organization', 'de_identified_global')),
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX feedback_reason ON feedback (reason_code, created_at);
CREATE INDEX feedback_target ON feedback (target_type, target_id);
ALTER TABLE feedback ENABLE ROW LEVEL SECURITY;
CREATE POLICY org_isolation ON feedback USING (organization_id = current_org()) WITH CHECK (organization_id = current_org());
CREATE TRIGGER feedback_immutable BEFORE UPDATE OR DELETE ON feedback FOR EACH ROW EXECUTE FUNCTION forbid_change();

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT SELECT, INSERT ON feedback TO tip_app;
  END IF;
END $$;
"""


def upgrade():
    op.execute(UP)


def downgrade():
    op.execute("""
DROP TABLE IF EXISTS feedback;
ALTER TABLE requirement DROP CONSTRAINT IF EXISTS requirement_review_status;
ALTER TABLE requirement DROP COLUMN IF EXISTS reviewed_at, DROP COLUMN IF EXISTS reviewed_by;
""")
