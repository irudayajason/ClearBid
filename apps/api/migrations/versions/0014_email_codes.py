"""D-019 (4 Dec 2026): one-time codes by email, a verified email address, and password reset by an emailed code.

- app_user.email_verified_at: set when the person enters a code sent to their address, resets their password with one,
  or signs in with Google (Google says the address is verified).
- otp_challenge.channel ('sms' or 'email') with the destination in phone or email; purpose 'reset' for a password reset.

Revision ID: 0014
"""
from alembic import op

revision = "0014"
down_revision = "0013"


def upgrade():
    op.execute("""
ALTER TABLE app_user ADD COLUMN email_verified_at timestamptz;
ALTER TABLE otp_challenge ALTER COLUMN phone DROP NOT NULL;
ALTER TABLE otp_challenge ADD COLUMN channel text NOT NULL DEFAULT 'sms' CHECK (channel IN ('sms', 'email')),
                          ADD COLUMN email text;
ALTER TABLE otp_challenge ADD CONSTRAINT otp_challenge_destination
  CHECK ((channel = 'sms' AND phone IS NOT NULL) OR (channel = 'email' AND email IS NOT NULL));
ALTER TABLE otp_challenge DROP CONSTRAINT otp_challenge_purpose_check;
ALTER TABLE otp_challenge ADD CONSTRAINT otp_challenge_purpose_check CHECK (purpose IN ('login', 'enroll', 'reset'));
DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_app') THEN
    GRANT UPDATE (email_verified_at) ON app_user TO tip_app;
  END IF;
END $$;
""")


def downgrade():
    op.execute("""
DELETE FROM otp_challenge WHERE channel = 'email' OR purpose = 'reset';
ALTER TABLE otp_challenge DROP CONSTRAINT otp_challenge_purpose_check;
ALTER TABLE otp_challenge ADD CONSTRAINT otp_challenge_purpose_check CHECK (purpose IN ('login', 'enroll'));
ALTER TABLE otp_challenge DROP CONSTRAINT otp_challenge_destination;
ALTER TABLE otp_challenge DROP COLUMN email, DROP COLUMN channel;
ALTER TABLE otp_challenge ALTER COLUMN phone SET NOT NULL;
ALTER TABLE app_user DROP COLUMN email_verified_at;
""")
