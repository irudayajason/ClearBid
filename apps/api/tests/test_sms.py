"""D-017: Fast2SMS routes, and the provider's refusal reason reaches the person (never the code in a log)."""
from types import SimpleNamespace

import httpx
import pytest

from tip_api import sms


def _s(**kw):
    return SimpleNamespace(**{"sms_provider": "fast2sms", "fast2sms_key": "k", "fast2sms_route": "q",
                              "fast2sms_sender": None, "fast2sms_template": None, **kw})


class _Resp:
    def __init__(self, status, body):
        self.status_code, self._b = status, body

    def json(self):
        return self._b


@pytest.mark.parametrize("route,expect", [("q", "message"), ("otp", "variables_values")])
def test_fast2sms_routes(monkeypatch, route, expect):
    sent = {}
    monkeypatch.setattr(httpx, "post", lambda url, **kw: sent.update(kw) or _Resp(200, {"return": True}))
    sms.send_code(_s(fast2sms_route=route), "+919876543210", "123456")
    assert sent["json"]["route"] == route and sent["json"]["numbers"] == "9876543210" and expect in sent["json"]


def test_fast2sms_dlt_needs_sender_and_template():
    with pytest.raises(sms.SmsError, match="TIP_FAST2SMS_SENDER"):
        sms.send_code(_s(fast2sms_route="dlt"), "+919876543210", "123456")


def test_fast2sms_refusal_reason_shown(monkeypatch, caplog):
    monkeypatch.setattr(httpx, "post", lambda url, **kw: _Resp(200, {"return": False, "message": "Complete KYC to use this route"}))
    with pytest.raises(sms.SmsError, match="Complete KYC"):
        sms.send_code(_s(fast2sms_route="otp"), "+919876543210", "654321")
    assert "654321" not in caplog.text
