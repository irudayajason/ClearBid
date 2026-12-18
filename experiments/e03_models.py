"""E-03 model benchmark (T-203): can a shortlisted model run usefully on this machine?

python experiments/e03_models.py --models gemma4:e4b,qwen3.5:9b [--out <run dir>]

Same 8 windows for every model, temperature 0, seed 7, num_ctx 8192, JSON-schema constrained output.
Measures load time, prompt and generation speed, wall time, GPU offload share, VRAM, runner RAM,
GPU temperature, JSON validity, quote faithfulness (quotes found verbatim or normalised in the window)
and repeat stability (3 windows run twice). Faithfulness is not accuracy: recall needs human labels (E-04).
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import DOCS, Sampler, run_dir, save  # noqa: E402
from windows import page_texts, windows  # noqa: E402

import psutil  # noqa: E402
import requests  # noqa: E402

from aiengine.llm import OllamaAdapter  # noqa: E402
from aiengine.validate import check_quote  # noqa: E402

PAGES = [21, 22, 27, 53, 76, 77, 78, 111, 154]    # scoring, Table A, contract, eligibility, scope, penalties
REPEAT = 3
SCHEMA = {
    "type": "object", "required": ["requirements"],
    "properties": {"requirements": {"type": "array", "items": {
        "type": "object", "required": ["quote", "category", "modality"],
        "properties": {
            "quote": {"type": "string"},
            "category": {"type": "string", "enum": ["metadata", "eligibility", "emd", "bom", "scope", "technical", "commercial",
                                                     "proof", "submission", "scoring", "legal", "other"]},
            "modality": {"type": "string", "enum": ["mandatory", "preferred", "informational", "unknown"]}}}}}}
SYSTEM = ("You extract every requirement a bidder must meet from a government tender excerpt. "
          "Copy each requirement's sentence exactly as written into 'quote'. Do not paraphrase, summarise or invent. "
          "If the excerpt has no requirements, return an empty list.")


def runner_rss_mb():
    total = 0
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower().startswith(("ollama", "llama")):
            try:
                total += p.memory_info().rss
            except psutil.Error:
                pass
    return round(total / 2**20)


def ps(model):
    for m in requests.get("http://127.0.0.1:11434/api/ps", timeout=10).json().get("models", []):
        if m["name"].startswith(model) or m["model"].startswith(model):
            return {"size_mb": m["size"] // 2**20, "size_vram_mb": m.get("size_vram", 0) // 2**20,
                    "gpu_share": round(m.get("size_vram", 0) / m["size"], 3) if m["size"] else None,
                    "context_length": m.get("context_length")}
    return None


def bench(model, wins, out):
    llm = OllamaAdapter(model)
    calls, peak_runner = [], 0
    with Sampler() as s:
        t0 = time.time()
        llm.generate_json("Reply with JSON.", "Say ok.", {"type": "object", "properties": {"ok": {"type": "string"}}})
        load_s = time.time() - t0
        mem = ps(model)
        for w in wins + wins[:REPEAT]:
            try:
                obj, st = llm.generate_json(SYSTEM, w["text"], SCHEMA)
            except Exception as e:
                calls.append({"window": w["id"], "error": f"{type(e).__name__}: {e}"})
                continue
            peak_runner = max(peak_runner, runner_rss_mb())
            reqs = (obj or {}).get("requirements", []) if isinstance(obj, dict) else []
            ver = [check_quote(r.get("quote", ""), w["text"]) for r in reqs if isinstance(r, dict)]
            calls.append({"window": w["id"], "pages": w["pages"], "prompt_tokens": st.prompt_tokens, "output_tokens": st.output_tokens,
                          "prompt_tok_s": round(st.prompt_tokens / st.prompt_s, 1) if st.prompt_s else None,
                          "gen_tok_s": round(st.tokens_per_s, 1), "wall_s": round(st.wall_s, 2), "valid_json": st.valid_json,
                          "n_requirements": len(reqs), "quotes_verified": sum(v != "unverified" for v in ver),
                          "output": obj, "raw_if_invalid": None if st.valid_json else st.raw[:2000]})
            print(model, w["id"], calls[-1]["wall_s"], "s", calls[-1]["n_requirements"], "reqs", flush=True)
    llm.unload()
    ok = [c for c in calls[:len(wins)] if "error" not in c]
    rep = [(a, b) for a, b in zip(calls[:REPEAT], calls[len(wins):]) if "error" not in a and "error" not in b]
    nq = sum(c["n_requirements"] for c in ok)
    summary = {
        "model": model, "load_s": round(load_s, 1), "memory": mem, "runner_peak_rss_mb": peak_runner, "resources": s.summary(),
        "windows": len(wins), "errors": sum("error" in c for c in calls),
        "mean_wall_s": round(sum(c["wall_s"] for c in ok) / len(ok), 2) if ok else None,
        "mean_gen_tok_s": round(sum(c["gen_tok_s"] for c in ok) / len(ok), 1) if ok else None,
        "mean_prompt_tok_s": round(sum(c["prompt_tok_s"] or 0 for c in ok) / len(ok), 1) if ok else None,
        "valid_json_rate": round(sum(c["valid_json"] for c in ok) / len(ok), 3) if ok else None,
        "requirements": nq, "quote_faithfulness": round(sum(c["quotes_verified"] for c in ok) / nq, 3) if nq else None,
        "repeat_identical": f"{sum(json.dumps(a['output'], sort_keys=True) == json.dumps(b['output'], sort_keys=True) for a, b in rep)}/{len(rep)}",
    }
    save(out / f"calls_{model.replace(':', '_')}.json", calls)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    texts = page_texts(DOCS["RFP-BOB"])
    wins = windows(texts, set(PAGES))
    all_wins = windows(texts)
    out = Path(a.out) if a.out else run_dir("E-03", {"pages": PAGES, "windows": len(wins), "options": OllamaAdapter.DEFAULTS,
                                                     "system": SYSTEM, "schema": SCHEMA, "repeat": REPEAT})
    res = []
    for m in a.models.split(","):
        r = bench(m, wins, out)
        r["full_rfp_windows"] = len(all_wins)
        r["projected_full_rfp_hours"] = round(r["mean_wall_s"] * len(all_wins) / 3600, 2) if r["mean_wall_s"] else None
        res.append(r)
        save(out / "summary.json", res)
        print(json.dumps(r, indent=1), flush=True)
    print(out)
