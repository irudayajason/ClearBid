"""Intelligence pack settings (P7, FR-45, decision D-014).

A pack is a versioned set of settings the hub attaches to every job it queues (input.options.pack); the run manifest
records its version. The worker applies the settings for the length of one job and restores the previous ones after,
so a rollback on the hub restores the previous behaviour on the next job. Only the keys below exist; anything else is
refused by the hub.
"""
from contextlib import contextmanager

DEFAULTS = {
    "model": "gemma4:e4b",            # Ollama model for the model pass and compliance judging
    "model_options": {},              # merged into the adapter's options (temperature, seed, num_ctx, num_thread)
    "skip_contents_windows": True,    # KI-28: do not ask the model about contents and cover windows
    "number_words": True,             # KI-32: "three years" holds 3 in the threshold check
    "table_row_min_words": 8,         # a numbered table row without obligation words is an item from this many words
}
TYPES = {"model": str, "model_options": dict, "skip_contents_windows": bool, "number_words": bool, "table_row_min_words": int}
_current = dict(DEFAULTS)
_raw: dict = {}                       # the settings as the pack gave them, without defaults


def get(key: str):
    return _current[key]


def validate(settings: dict) -> list[str]:
    """Problems with a settings object, in plain words; empty when it is valid."""
    out = [f"unknown setting {k}" for k in settings if k not in DEFAULTS]
    for k, t in TYPES.items():
        if k not in settings:
            continue
        v = settings[k]
        if not isinstance(v, t) or (t is int and isinstance(v, bool)):        # True is an int in Python; not here
            out.append(f"{k} must be {t.__name__}")
    if isinstance(settings.get("table_row_min_words"), int) and not 1 <= settings["table_row_min_words"] <= 50:
        out.append("table_row_min_words must be between 1 and 50")
    return out


@contextmanager
def applied(settings: dict | None):
    global _current, _raw
    old, old_raw = _current, _raw
    _current, _raw = {**DEFAULTS, **(settings or {})}, dict(settings or {})
    try:
        yield _current
    finally:
        _current, _raw = old, old_raw


def llm_for(llm, settings: dict | None = None):
    """The adapter a job should use: the worker's own, unless the pack names another model or model options."""
    s = _raw if settings is None else settings
    if llm is not None and getattr(llm, "name", "ollama") != "ollama":   # D-016: an API model is chosen in the portal, not the pack
        return llm
    if llm is None or (s.get("model", getattr(llm, "model", None)) == getattr(llm, "model", None) and not s.get("model_options")):
        return llm
    clone = type(llm)(s.get("model") or llm.model, url=getattr(llm, "url", "http://127.0.0.1:11434"))
    clone.DEFAULTS = {**getattr(llm, "DEFAULTS", {}), **(s.get("model_options") or {})}
    return clone
