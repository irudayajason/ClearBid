"""AI provider settings (D-016). An administrator or AI steward picks where the model runs: the local Ollama on the
worker (default, nothing leaves the office) or a paid API (Sarvam, Groq, Gemini or any OpenAI-compatible service).

GET  /ai-settings          the current choice; the key itself is never returned, only whether one is set and its end
PUT  /ai-settings          change it; an empty api_key keeps the stored one, clear_key removes it
POST /ai-settings/test     one tiny request to the provider with the stored settings, to check the key works
GET  /worker/ai-config     the worker's copy, with the key, over the worker's bearer token only

AI is used in three places only, each switchable: the requirement check (model pass), the one-paragraph summary per
uploaded document, and the compliance judge. Company documents go to a remote provider only if use_for_compliance
is on (off by default). Everything else (parsing, rules, GeM fields, dates, checklist, conflicts) stays code.
"""
import time
from typing import Literal

import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from ..audit import record
from ..db import one
from ..errors import ApiError
from ..secretbox import hint
from ..security import Principal, WorkerPrincipal, current_worker, permission

router = APIRouter()

PROVIDERS = {
    "ollama": {"label": "Local model (Ollama on the worker)", "base_url": "", "model": "gemma4:e4b", "needs_key": False,
               "note": "Free and private, but slow without a GPU: about 30 seconds a window on a laptop CPU."},
    "sarvam": {"label": "Sarvam AI", "base_url": "https://api.sarvam.ai/v1", "model": "sarvam-105b", "needs_key": True,
               "note": "Indian provider, pay as you go in rupees. Turn off training on your data in the Sarvam dashboard."},
    "groq": {"label": "Groq", "base_url": "https://api.groq.com/openai/v1", "model": "openai/gpt-oss-120b", "needs_key": True,
             "note": "Very fast. Free plan has daily limits; the paid plan is pay as you go in US dollars."},
    "gemini": {"label": "Google Gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-3.1-flash-lite",
               "needs_key": True, "note": "Google AI Studio key. Free tier data may be used by Google; use a paid key for tender text."},
    "openai_compatible": {"label": "Other OpenAI-compatible API", "base_url": "", "model": "", "needs_key": True,
                          "note": "Any service with a /chat/completions endpoint."},
}
Provider = Literal["ollama", "sarvam", "groq", "gemini", "openai_compatible"]


def _row(c) -> dict | None:
    return one(c, """SELECT s.*, u.display_name AS updated_by_name FROM ai_setting s LEFT JOIN app_user u ON u.id = s.updated_by""")


def _public(r: dict | None) -> dict:
    if not r:
        d = PROVIDERS["ollama"]
        return {"provider": "ollama", "base_url": d["base_url"], "model": d["model"], "key_set": False, "key_hint": None,
                "use_for_extraction": True, "use_for_summaries": True, "use_for_compliance": False, "parallel": 4,
                "updated_at": None, "updated_by_name": None, "row_version": 0, "providers": PROVIDERS}
    return {"provider": r["provider"], "base_url": r["base_url"] or PROVIDERS[r["provider"]]["base_url"], "model": r["model"],
            "key_set": bool(r["api_key_enc"]), "key_hint": r["key_hint"], "use_for_extraction": r["use_for_extraction"],
            "use_for_summaries": r["use_for_summaries"], "use_for_compliance": r["use_for_compliance"], "parallel": r["parallel"],
            "updated_at": r["updated_at"].isoformat() if r["updated_at"] else None, "updated_by_name": r["updated_by_name"],
            "row_version": r["row_version"], "providers": PROVIDERS}


@router.get("/ai-settings")
def get_settings(request: Request, p: Principal = Depends(permission("ai.configure"))):
    with request.app.state.db.org(p.org_id) as c:
        return _public(_row(c))


class AiIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Provider
    model: str = Field(min_length=1, max_length=200)
    base_url: str | None = Field(default=None, max_length=300)
    api_key: str | None = Field(default=None, max_length=500)      # write-only; empty keeps the stored key
    clear_key: bool = False
    use_for_extraction: bool = True
    use_for_summaries: bool = True
    use_for_compliance: bool = False
    parallel: int = Field(default=4, ge=1, le=16)


@router.put("/ai-settings")
def put_settings(body: AiIn, request: Request, p: Principal = Depends(permission("ai.configure"))):
    base = (body.base_url or "").strip().rstrip("/") or PROVIDERS[body.provider]["base_url"]
    if body.provider != "ollama":
        if not base.startswith("https://"):
            raise ApiError(422, "E_VALIDATION", "A remote AI service must use an https:// address",
                           errors=[{"loc": ["base_url"], "msg": "https required"}])
    elif base and not base.startswith(("http://", "https://")):
        raise ApiError(422, "E_VALIDATION", "The Ollama address must start with http:// or https://")
    key = (body.api_key or "").strip()
    box = request.app.state.secrets
    with request.app.state.db.org(p.org_id) as c:
        old = _row(c)
        sealed, khint = (old or {}).get("api_key_enc"), (old or {}).get("key_hint")
        if body.clear_key:
            sealed, khint = None, None
        if key:
            sealed, khint = box.seal(key), hint(key)
        if PROVIDERS[body.provider]["needs_key"] and not sealed:
            raise ApiError(422, "E_VALIDATION", f"Enter the {PROVIDERS[body.provider]['label']} API key",
                           errors=[{"loc": ["api_key"], "msg": "required for this provider"}])
        c.execute(text("""INSERT INTO ai_setting (organization_id, provider, base_url, model, api_key_enc, key_hint, use_for_extraction,
                          use_for_summaries, use_for_compliance, parallel, updated_by, updated_at)
                          VALUES (:o, :p, :b, :m, :k, :h, :ue, :us, :uc, :par, :u, now())
                          ON CONFLICT (organization_id) DO UPDATE SET provider = :p, base_url = :b, model = :m, api_key_enc = :k, key_hint = :h,
                          use_for_extraction = :ue, use_for_summaries = :us, use_for_compliance = :uc, parallel = :par, updated_by = :u,
                          updated_at = now(), row_version = ai_setting.row_version + 1"""),
                  {"o": p.org_id, "p": body.provider, "b": base or None, "m": body.model.strip(), "k": sealed, "h": khint,
                   "ue": body.use_for_extraction, "us": body.use_for_summaries, "uc": body.use_for_compliance, "par": body.parallel, "u": p.user_id})
        # The key is never audited; only that it changed.
        record(c, p.org_id, ("user", p.user_id), "ai.settings_change", "organization", p.org_id,
               before={k: old[k] for k in ("provider", "model", "base_url", "use_for_extraction", "use_for_summaries", "use_for_compliance",
                                           "parallel")} if old else None,
               after={"provider": body.provider, "model": body.model, "base_url": base or None, "key_changed": bool(key) or body.clear_key,
                      "use_for_extraction": body.use_for_extraction, "use_for_summaries": body.use_for_summaries,
                      "use_for_compliance": body.use_for_compliance, "parallel": body.parallel},
               trace_id=request.state.trace_id)
        return _public(_row(c))


def _headers(provider: str, key: str) -> dict:
    h = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    if provider == "sarvam":
        h["api-subscription-key"] = key
    return h


@router.post("/ai-settings/test")
def test_settings(request: Request, p: Principal = Depends(permission("ai.configure"))):
    with request.app.state.db.org(p.org_id) as c:
        r = _row(c)
    cfg = _public(r)
    t0 = time.perf_counter()
    try:
        if cfg["provider"] == "ollama":
            url = (cfg["base_url"] or "http://127.0.0.1:11434").rstrip("/")
            resp = httpx.get(f"{url}/api/version", timeout=10)
            ok = resp.status_code == 200
            detail = f"Ollama {resp.json().get('version')} answered" if ok else f"HTTP {resp.status_code}"
            detail += ". The worker uses its own TIP_OLLAMA_URL if this address is empty."
        else:
            key = request.app.state.secrets.open(r["api_key_enc"]) if r else None
            if not key:
                raise ApiError(409, "E_CONFLICT_STATE", "No API key is stored, or it was stored under another secret key. Enter it again.")
            body = {"model": cfg["model"], "max_tokens": 200, "temperature": 0,
                    "messages": [{"role": "user", "content": 'Reply with the JSON {"ok": true} and nothing else.'}]}
            if cfg["provider"] == "sarvam":
                body["reasoning_effort"] = None
            resp = httpx.post(f"{cfg['base_url']}/chat/completions", headers=_headers(cfg["provider"], key), json=body, timeout=60)
            ok = resp.status_code == 200
            if ok:
                usage = resp.json().get("usage") or {}
                detail = f"The model answered ({usage.get('total_tokens', '?')} tokens used)."
            elif resp.status_code in (401, 403):
                detail = "The provider refused the key. Check that it was copied whole and is active."
            elif resp.status_code == 402:
                detail = "The key works but the account has no credit left."
            elif resp.status_code == 429:
                detail = "The key works but the provider's rate limit was hit. Try again in a minute."
            elif resp.status_code == 404:
                detail = f"The provider does not know the model '{cfg['model']}' or the address is wrong."
            else:
                detail = f"The provider answered HTTP {resp.status_code}."
    except httpx.HTTPError as e:
        ok, detail = False, f"Could not reach the provider: {type(e).__name__}"
    return {"ok": ok, "provider": cfg["provider"], "model": cfg["model"], "latency_ms": round((time.perf_counter() - t0) * 1000), "detail": detail}


@router.get("/worker/ai-config")
def worker_config(request: Request, w: WorkerPrincipal = Depends(current_worker)):
    with request.app.state.db.org(w.org_id) as c:
        r = _row(c)
    cfg = _public(r)
    cfg.pop("providers")
    cfg.pop("updated_by_name")
    cfg["api_key"] = request.app.state.secrets.open(r["api_key_enc"]) if r else None
    if cfg["provider"] != "ollama" and not cfg["api_key"]:
        cfg["provider"], cfg["model"], cfg["base_url"] = "ollama", PROVIDERS["ollama"]["model"], ""   # no usable key: stay local
        cfg["key_missing"] = True
    if cfg["provider"] == "ollama" and r is None:
        cfg["model"] = None              # nothing chosen yet: the worker keeps its own TIP_MODEL
    return cfg
