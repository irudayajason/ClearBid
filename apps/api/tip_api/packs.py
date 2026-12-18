"""Intelligence packs on the hub (P7, FR-45, decision D-014). The active pack's settings travel with every job the hub
queues (input.options.pack) and its version is stamped on the job (pack_version), which the run manifest records.
The keys and types mirror intelligence/aiengine/pack.py; the hub refuses anything else."""
from .db import one

TYPES = {"model": str, "model_options": dict, "skip_contents_windows": bool, "number_words": bool, "table_row_min_words": int}
DEFAULT_VERSION = "0.1.0"


def problems(settings: dict) -> list[str]:
    out = [f"unknown setting {k}" for k in settings if k not in TYPES]
    for k, t in TYPES.items():
        if k in settings:
            v = settings[k]
            if not isinstance(v, t) or (t is int and isinstance(v, bool)):
                out.append(f"{k} must be {t.__name__}")
    if isinstance(settings.get("table_row_min_words"), int) and not 1 <= settings["table_row_min_words"] <= 50:
        out.append("table_row_min_words must be between 1 and 50")
    if isinstance(settings.get("model_options"), dict):
        bad = set(settings["model_options"]) - {"temperature", "seed", "num_ctx", "num_thread", "num_predict"}
        if bad:
            out.append(f"unknown model option(s): {', '.join(sorted(bad))}")
    return out


def active(c) -> dict | None:
    return one(c, "SELECT id, version, settings FROM intelligence_pack WHERE state = 'active'")


def stamp(c, inp: dict) -> tuple[dict, str]:
    """The job input with the active pack's settings attached, and the pack version for the job row."""
    opts = dict(inp.get("options") or {})
    if "pack" in opts:                                   # an evaluation carries the candidate pack itself
        return inp, opts.get("pack_version") or DEFAULT_VERSION
    pk = active(c)
    if not pk:
        return inp, DEFAULT_VERSION
    return {**inp, "options": {**opts, "pack": pk["settings"]}}, pk["version"]
