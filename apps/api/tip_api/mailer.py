"""D-019: sending the one-time code by email.

console  writes the code to the hub log (development; nothing is sent). With TIP_EMAIL_DEV_ECHO=1 the code is also
         returned to the screen.
smtp     any mail server: TIP_SMTP_HOST, TIP_SMTP_PORT (587 STARTTLS, 465 TLS), TIP_SMTP_USER, TIP_SMTP_PASSWORD,
         TIP_SMTP_FROM. Gmail: smtp.gmail.com, port 587, the Gmail address and a 16-letter app password
         (myaccount.google.com/apppasswords; needs 2-Step Verification on that Google account). About 500 mails a day.
         Brevo, Zoho, Amazon SES and Resend give SMTP settings the same way.
fixed    the code is always TIP_OTP_FIXED_CODE: nothing is sent, logged or shown (one person on their own machine).
The real providers never log the code, and addresses are masked in every log line.
"""
import logging
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr, make_msgid

from .config import Settings

log = logging.getLogger("tip.mail")

SUBJECT = {"login": "{code} is your ClearBid sign-in code",
           "enroll": "{code} confirms your email for ClearBid",
           "reset": "{code} resets your ClearBid password"}
WHAT = {"login": "sign in", "enroll": "confirm this email address", "reset": "choose a new password"}


class MailError(Exception):
    pass


def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    return local[:2] + "•" * max(1, len(local) - 2) + "@" + domain


def message(s: Settings, to: str, code: str, purpose: str) -> EmailMessage:
    m = EmailMessage()
    m["Subject"] = SUBJECT[purpose].format(code=code)
    m["From"] = formataddr(("ClearBid", s.smtp_from or ""))
    m["To"] = to
    m["Message-ID"] = make_msgid(domain=(s.smtp_from or "tender.desk").split("@")[-1])
    ignore = ("If you did not ask for this, ignore this email and nothing changes."
              if purpose != "login" else "If you did not try to sign in, someone has your password: change it.")
    m.set_content(f"Your code to {WHAT[purpose]} is {code}\n\nIt expires in 5 minutes. Do not share it with anyone.\n\n{ignore}\n")
    m.add_alternative(f"""<div style="font-family:system-ui,sans-serif;max-width:420px;color:#1c1a17">
<p>Your code to {WHAT[purpose]}:</p>
<p style="font-size:30px;font-weight:700;letter-spacing:6px;margin:12px 0">{code}</p>
<p style="color:#6b655c">It expires in 5 minutes. Do not share it with anyone.</p>
<p style="color:#6b655c">{ignore}</p></div>""", subtype="html")
    return m


def send_code(s: Settings, to: str, code: str, purpose: str) -> None:
    if s.email_provider == "fixed":
        log.info("Sign-in code for %s: fixed code, nothing sent", mask_email(to))
        return
    if s.email_provider == "console":
        log.warning("Email (console, not sent) to %s: %s", mask_email(to), code)
        return
    if s.email_provider != "smtp":
        raise MailError(f"Unknown email provider {s.email_provider}")
    if not (s.smtp_host and s.smtp_from):
        raise MailError("The mail server is not configured (TIP_SMTP_HOST and TIP_SMTP_FROM)")
    m = message(s, to, code, purpose)
    try:
        ctx = ssl.create_default_context()
        if s.smtp_port == 465:
            server = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=15, context=ctx)
        else:
            server = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15)
        with server:
            if s.smtp_port != 465:
                server.starttls(context=ctx)
            if s.smtp_user:
                server.login(s.smtp_user, s.smtp_password or "")
            server.send_message(m)
    except smtplib.SMTPAuthenticationError as e:
        log.error("Email to %s failed: the mail server refused the login", mask_email(to))
        raise MailError("The mail server refused the login. Check TIP_SMTP_USER and the app password.") from e
    except smtplib.SMTPRecipientsRefused as e:
        raise MailError("The mail server refused this address") from e
    except (smtplib.SMTPException, OSError) as e:
        log.error("Email to %s failed: %s", mask_email(to), type(e).__name__)
        raise MailError(f"The mail server could not be reached ({type(e).__name__})") from e
    log.info("Email code sent to %s", mask_email(to))
