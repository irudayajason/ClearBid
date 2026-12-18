"""D-017: sending the one-time sign-in code by SMS.

fixed    the code is always TIP_OTP_FIXED_CODE (4 to 8 digits): nothing is sent, logged or shown. One person on their
         own machine only; anyone who learns the code passes the second step.
console  writes the code to the hub log (development; nothing is sent). With TIP_SMS_DEV_ECHO=1 the code is also
         returned to the screen, so a prototype can be tried without an SMS account.
twilio   TIP_TWILIO_SID, TIP_TWILIO_TOKEN, TIP_TWILIO_FROM.
fast2sms TIP_FAST2SMS_KEY (Indian numbers) and TIP_FAST2SMS_ROUTE:
         q    Quick SMS, our own wording, no DLT registration (costs more per SMS);
         otp  Fast2SMS's OTP route ("Your OTP: 123456"); may need their KYC;
         dlt  an approved DLT template: also TIP_FAST2SMS_SENDER and TIP_FAST2SMS_TEMPLATE (the message ID).
The code itself is never logged by the real providers, and the number is masked in every log line.
"""
import logging

import httpx

from .config import Settings

log = logging.getLogger("tip.sms")


class SmsError(Exception):
    pass


def mask(phone: str) -> str:
    return phone[:3] + "•" * max(0, len(phone) - 7) + phone[-4:]


def send_code(s: Settings, phone: str, code: str) -> None:
    text = f"{code} is your ClearBid sign-in code. It expires in 5 minutes. Do not share it."
    if s.sms_provider == "fixed":
        log.info("Sign-in code for %s: fixed code, nothing sent", mask(phone))
        return
    if s.sms_provider == "console":
        log.warning("SMS (console, not sent) to %s: %s", mask(phone), code)
        return
    try:
        if s.sms_provider == "twilio":
            if not (s.twilio_sid and s.twilio_token and s.twilio_from):
                raise SmsError("Twilio is not configured")
            r = httpx.post(f"https://api.twilio.com/2010-04-01/Accounts/{s.twilio_sid}/Messages.json",
                           auth=(s.twilio_sid, s.twilio_token), data={"To": phone, "From": s.twilio_from, "Body": text}, timeout=15)
        elif s.sms_provider == "fast2sms":
            if not s.fast2sms_key:
                raise SmsError("Fast2SMS is not configured")
            if not phone.startswith("+91"):
                raise SmsError("Fast2SMS sends to Indian numbers only")
            r = httpx.post("https://www.fast2sms.com/dev/bulkV2", headers={"authorization": s.fast2sms_key},
                           json=fast2sms_body(s, phone, code, text), timeout=15)
            body = _json(r)
            if r.status_code < 300 and body.get("return") is False:          # Fast2SMS refuses with HTTP 200
                log.error("SMS to %s refused by fast2sms: %s", mask(phone), _reason(body))
                raise SmsError(f"Fast2SMS refused the message: {_reason(body)}")
            if r.status_code >= 300:
                log.error("SMS to %s failed: HTTP %s %s", mask(phone), r.status_code, _reason(body))
                raise SmsError(f"Fast2SMS refused the message (HTTP {r.status_code}): {_reason(body)}")
        else:
            raise SmsError(f"Unknown SMS provider {s.sms_provider}")
    except httpx.HTTPError as e:
        raise SmsError(f"SMS provider unreachable: {type(e).__name__}") from e
    if r.status_code >= 300:
        log.error("SMS to %s failed: HTTP %s", mask(phone), r.status_code)
        raise SmsError(f"SMS provider refused the message (HTTP {r.status_code})")
    log.info("SMS code sent to %s via %s", mask(phone), s.sms_provider)


def fast2sms_body(s: Settings, phone: str, code: str, text: str) -> dict:
    number = phone[3:]
    route = s.fast2sms_route
    if route == "otp":
        return {"route": "otp", "variables_values": code, "numbers": number}
    if route == "dlt":
        if not (s.fast2sms_sender and s.fast2sms_template):
            raise SmsError("Fast2SMS DLT route needs TIP_FAST2SMS_SENDER and TIP_FAST2SMS_TEMPLATE")
        return {"route": "dlt", "sender_id": s.fast2sms_sender, "message": s.fast2sms_template,
                "variables_values": code, "numbers": number, "flash": "0"}
    if route == "q":
        return {"route": "q", "message": text, "numbers": number, "flash": "0"}
    raise SmsError(f"Unknown Fast2SMS route {route}")


def _json(r) -> dict:
    try:
        b = r.json()
        return b if isinstance(b, dict) else {}
    except ValueError:
        return {}


def _reason(body: dict) -> str:
    m = body.get("message")
    if isinstance(m, list):
        m = "; ".join(str(x) for x in m)
    return str(m or body.get("status_code") or "no reason given")[:200]
