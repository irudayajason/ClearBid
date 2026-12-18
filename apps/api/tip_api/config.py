"""Settings from the environment. No secret has a default; see deploy/.env.example."""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_dsn: str
    storage_dir: Path
    contracts_dir: Path
    session_hours: int = 12
    lease_seconds: int = 300
    max_upload_mb: int = 100
    cookie_secure: bool = False
    login_max_failures: int = 5          # D-015: failed sign-ins per address and email within the window
    login_window_s: int = 900
    # D-016: the upload fast lane (document type, tender facts, AI summary) runs before the full parse.
    fast_lane: bool = False
    secret_key: str | None = None        # encrypts stored AI keys; without it a key file is made in the storage folder
    # D-017: sign-up, Google and the mobile one-time code.
    signup_enabled: bool = True
    signup_org: str | None = None        # the organisation new accounts join; default: the only one there is
    mfa_required: bool = False           # every account must pass a mobile code (set TIP_MFA_REQUIRED=1)
    sms_provider: str = "console"        # console | twilio | fast2sms | fixed
    otp_fixed_code: str | None = None    # fixed provider only: the same code every time, never sent or shown (own laptop only)
    sms_dev_echo: bool = False           # console provider only: return the code to the screen (development)
    # D-019: where one-time codes go, and the mail server.
    otp_channel: str = "sms"             # sms | email
    email_provider: str = "console"      # console | smtp | fixed
    email_dev_echo: bool = False         # console provider only: return the code to the screen (development)
    smtp_host: str | None = None
    smtp_port: int = 587                 # 587 STARTTLS, 465 TLS
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None
    twilio_sid: str | None = None
    twilio_token: str | None = None
    twilio_from: str | None = None
    fast2sms_key: str | None = None
    fast2sms_route: str = "q"            # q (Quick SMS, no DLT) | otp | dlt
    fast2sms_sender: str | None = None   # dlt route: approved sender ID
    fast2sms_template: str | None = None # dlt route: Fast2SMS message ID of the approved template
    google_client_id: str | None = None
    google_client_secret: str | None = None
    public_url: str = "http://localhost:5173"   # where the browser reaches the portal; Google returns here


def _on(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default) == "1"


def load() -> Settings:
    root = Path(__file__).resolve().parents[3]
    env = os.environ.get
    return Settings(
        app_dsn=os.environ["TIP_APP_DSN"],
        storage_dir=Path(env("TIP_STORAGE_DIR", root / ".data" / "files")),
        contracts_dir=Path(env("TIP_CONTRACTS_DIR", root / "contracts")),
        lease_seconds=int(env("TIP_LEASE_SECONDS", 300)),
        max_upload_mb=int(env("TIP_MAX_UPLOAD_MB", 100)),
        cookie_secure=_on("TIP_COOKIE_SECURE"),
        login_max_failures=int(env("TIP_LOGIN_MAX_FAILURES", 5)),
        login_window_s=int(env("TIP_LOGIN_WINDOW_S", 900)),
        fast_lane=_on("TIP_FAST_LANE", "1"),
        secret_key=env("TIP_SECRET_KEY") or None,
        signup_enabled=_on("TIP_SIGNUP_ENABLED", "1"),
        signup_org=env("TIP_SIGNUP_ORG") or None,
        mfa_required=_on("TIP_MFA_REQUIRED", "1"),
        sms_provider=env("TIP_SMS_PROVIDER", "console"),
        sms_dev_echo=_on("TIP_SMS_DEV_ECHO"),
        otp_fixed_code=env("TIP_OTP_FIXED_CODE") or None,
        otp_channel=(env("TIP_OTP_CHANNEL") or "sms").lower(),
        email_provider=(env("TIP_EMAIL_PROVIDER") or "console").lower(),
        email_dev_echo=_on("TIP_EMAIL_DEV_ECHO"),
        smtp_host=env("TIP_SMTP_HOST") or None,
        smtp_port=int(env("TIP_SMTP_PORT") or 587),
        smtp_user=env("TIP_SMTP_USER") or None,
        smtp_password=env("TIP_SMTP_PASSWORD") or None,
        smtp_from=env("TIP_SMTP_FROM") or env("TIP_SMTP_USER") or None,
        twilio_sid=env("TIP_TWILIO_SID") or None,
        twilio_token=env("TIP_TWILIO_TOKEN") or None,
        twilio_from=env("TIP_TWILIO_FROM") or None,
        fast2sms_key=env("TIP_FAST2SMS_KEY") or None,
        fast2sms_route=(env("TIP_FAST2SMS_ROUTE") or "q").lower(),
        fast2sms_sender=env("TIP_FAST2SMS_SENDER") or None,
        fast2sms_template=env("TIP_FAST2SMS_TEMPLATE") or None,
        google_client_id=env("TIP_GOOGLE_CLIENT_ID") or None,
        google_client_secret=env("TIP_GOOGLE_CLIENT_SECRET") or None,
        public_url=env("TIP_PUBLIC_URL", "http://localhost:5173").rstrip("/"),
    )
