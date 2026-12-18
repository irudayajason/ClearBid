"""Model requirement pass (P4-01, decision D-005). Local model only (Gemma 4 E4B via Ollama, E-03).

For each section-aware window (aiengine.windows) the model lists the bidder requirements it reads, each with the id of
the text unit it copied the quote from. Nothing the model says is evidence until the validation chain accepts it:

1. the cited unit must exist in the window; if the quote is in a different unit of the same window, that unit is used;
2. the quote must be in that unit, and in the PDF text layer of its page (or, for table rows, inside each cell's box);
3. a threshold's numbers must appear in the quote (check_numbers), or the threshold is dropped and the item kept;
4. modality comes from the words (Document 05: never guess mandatory): the quote's, then its lead-in's; the model's
   own label is used only to mark an item "informational", never to make it mandatory (0.2.0, D-007);
5. confidence is computed (validate.confidence), never taken from the model; every item needs review;
6. (0.2.0, D-007) items quoting a heading or a running header or footer are dropped; a list item or table row under a
   lead-in carries it (text = lead-in + quote, the lead-in as a second verified source); the buyer's own terms are
   "informational".

Answers are cached on disk by model, instructions and window text (D-007): the model is deterministic here
(temperature 0, fixed seed), so a cached answer is the answer it would give, and post-processing can be re-run
without the 40-minute model pass. A changed prompt or window misses the cache.

Accepted items are merged with the rule candidates (docintel.obligations): a model quote that contains, or is
contained in, a rule item confirms that item (found_by rules + model) and supplies category, disqualifying, proof and
threshold; anything else becomes a model-only item. Counts of everything dropped are returned as stats.
"""
import hashlib
import json
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

from aiengine import pack
from pathlib import Path
from typing import Callable

from aiengine.validate import check_numbers, check_quote, confidence
from aiengine.windows import Unit, render
from docintel import context
from docintel.obligations import REJECTION, item_modality

VERSION = "0.2.0"

MODEL = "gemma4:e4b"
CATEGORIES = ["eligibility", "emd", "bom", "scope", "technical", "commercial", "proof", "submission", "scoring", "legal", "other"]
OPERATORS = ["eq", "gte", "lte", "gt", "lt", "between", "exists"]
SCHEMA = {
    "type": "object", "required": ["requirements"],
    "properties": {"requirements": {"type": "array", "items": {
        "type": "object", "required": ["unit", "quote", "category", "modality", "disqualifying", "proof_required"],
        "properties": {
            "unit": {"type": "string"},
            "quote": {"type": "string"},
            "category": {"type": "string", "enum": CATEGORIES},
            "modality": {"type": "string", "enum": ["mandatory", "preferred", "informational", "unknown"]},
            "disqualifying": {"type": "boolean"},
            "proof_required": {"type": "array", "items": {"type": "string"}},
            "threshold": {"type": "object", "required": ["operator"], "properties": {
                "operator": {"type": "string", "enum": OPERATORS}, "value": {"type": ["number", "null"]},
                "value_max": {"type": ["number", "null"]}, "unit": {"type": ["string", "null"]}}}}}}}}
SYSTEM = """You read one excerpt of an Indian government or bank tender and list every requirement a bidder must meet.
The excerpt is a list of numbered text units like "[u00042] (p. 7) text". Lines starting "## Section:" give the heading the units sit under.

For each requirement return:
- unit: the id of the unit you copied it from, e.g. "u00042".
- quote: the requirement copied exactly, character for character, from that one unit. Never paraphrase, shorten words, merge units or add text.
- category: eligibility (who may bid: turnover, experience, registrations, certifications, blacklisting), emd (earnest money, bid security),
  bom (items and quantities to supply), scope (work and services to deliver), technical (functional or technical features),
  commercial (price, payment, taxes, penalties on payment), proof (documents to attach), submission (how and when to submit the bid),
  scoring (evaluation marks), legal (contract terms, liability, termination, disputes), other.
- modality: mandatory (shall, must, required, or an eligibility or compliance criterion), preferred (should, desirable), informational (describes what the buyer will do), unknown.
- disqualifying: true only if the text says the bid will be rejected or the bidder disqualified when it is not met.
- proof_required: documents the bidder must attach to show it is met, as named in the text; empty if none.
- threshold: only when the requirement sets a number (turnover, years, percentage, count): operator and the number exactly as written.

A requirement is something the bidder or the selected vendor must do, have or provide. Skip definitions, background, the buyer's own rights,
headings, and form templates. Each table row of a compliance or eligibility table is one requirement. If the excerpt has none, return an empty list."""


def key(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()


def ask(llm, window: list[Unit], options: dict | None = None) -> tuple[list[dict], dict]:
    obj, st = llm.generate_json(SYSTEM, render(window), SCHEMA, {"num_predict": 3072, **(options or {})})
    items = obj.get("requirements", []) if isinstance(obj, dict) else []
    return [i for i in items if isinstance(i, dict)], {"valid_json": st.valid_json, "wall_s": round(st.wall_s, 2),
                                                       "prompt_tokens": st.prompt_tokens, "output_tokens": st.output_tokens}


MAX_SPLITS = 2


def ask_split(llm, window: list[Unit], depth: int = 0) -> tuple[list[dict], dict]:
    """A dense window can need more output than the limit allows; the answer is then cut off and is not valid JSON
    (27 of 102 RFP windows in the first full run, all at exactly num_predict tokens). Such a window is asked again
    in two halves, at most MAX_SPLITS levels deep. Units are never cut, so every quote still lies in one unit."""
    items, st = ask(llm, window)
    if st["valid_json"] or len(window) < 2 or depth >= MAX_SPLITS:
        return items, st
    half = len(window) // 2
    a_items, a = ask_split(llm, window[:half], depth + 1)
    b_items, b = ask_split(llm, window[half:], depth + 1)
    return a_items + b_items, {"valid_json": a["valid_json"] and b["valid_json"], "wall_s": round(st["wall_s"] + a["wall_s"] + b["wall_s"], 2),
                               "prompt_tokens": st["prompt_tokens"] + a["prompt_tokens"] + b["prompt_tokens"],
                               "output_tokens": st["output_tokens"] + a["output_tokens"] + b["output_tokens"],
                               "splits": 1 + a.get("splits", 0) + b.get("splits", 0)}


def answer_key(model: str, window: list[Unit]) -> str:
    """What decides the model's answer: the model, the instructions, the output limit, the split depth and the window."""
    blob = json.dumps([model, SYSTEM, SCHEMA, 3072, MAX_SPLITS, render(window)], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class AnswerCache:
    """One JSON file per answered window. Only complete answers (valid JSON, no error) are stored."""
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def get(self, k: str) -> dict | None:
        f = self.root / f"{k}.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None

    def put(self, k: str, answer: dict) -> None:
        if answer["stats"].get("valid_json", False) and not answer["stats"].get("error"):
            (self.root / f"{k}.json").write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")


OBLIGATION_WORDS = re.compile(r"\b(shall|must|should|will be|required|requirement|mandator\w*|eligib\w*|criteri\w*|submit\w*|"
                              r"provid\w*|support\w*|compl\w*|reject\w*|disqualif\w*|bidder|vendor|contractor|undertak\w*|"
                              r"certif\w*|turnover|experience|warranty|penalt\w*|deliver\w*|minimum|maximum|at least|not less)\b", re.I)


TOC_LINE = re.compile(r"(\.{4,}|…{2,}|\s{3,})\s*\d{1,3}\s*$")


def _content(u: Unit) -> bool:
    """A sentence or list item, not a contents line, page header or address fragment."""
    t = u.text.strip()
    return len(t.split()) >= 6 and not TOC_LINE.search(t)


def worth_asking(w: list[Unit]) -> bool:
    """KI-28: a window goes to the model if it has a table row, a unit naming an obligation or criterion, or any unit
    that reads as a sentence or list item (feature lists often have no obligation word). Windows of contents lines,
    cover-page fragments and addresses are skipped; recall matters more than the minutes saved."""
    return any(u.table_id or OBLIGATION_WORDS.search(u.text) or _content(u) for u in w)


def run_windows(llm, wins: list[list[Unit]], done: dict | None = None, on_window: Callable[[int, dict], None] | None = None,
                cache: AnswerCache | None = None) -> dict:
    """Ask the model about every window not already in `done` (a checkpoint) or the cache; {window index: raw answer}.

    D-016: an API adapter declares how many requests may run at once (`parallel`); windows are then asked side by side
    and recorded as each one finishes (the checkpoint is keyed by window, so order does not matter). The local model
    keeps parallel = 1. A provider error that no retry can fix (no credit, key refused) fails the job instead of
    quietly leaving windows empty."""
    done = dict(done or {})
    model = getattr(llm, "model", "model")
    lock = threading.Lock()

    def record(i, ans):
        with lock:
            done[str(i)] = ans
            if on_window:
                on_window(i, done)

    todo = []
    for i, w in enumerate(wins):
        if str(i) in done:
            continue
        k = answer_key(model, w) if cache else None
        hit = cache.get(k) if cache else None
        if hit is not None:
            record(i, {"items": hit["items"], "stats": {**hit["stats"], "cached": True}})
        elif pack.get("skip_contents_windows") and not worth_asking(w):   # KI-28 (pack setting, D-014): nothing to find here
            record(i, {"items": [], "stats": {"skipped": "no_obligation_words", "valid_json": True}})
        else:
            todo.append((i, w, k))

    def one(i, w, k):
        try:
            items, st = ask_split(llm, w)
        except Exception as e:                       # one bad window must not lose the others; counted, never hidden
            if getattr(e, "fatal", False):
                raise
            items, st = [], {"valid_json": False, "error": f"{type(e).__name__}: {e}"[:200]}
        ans = {"items": items, "stats": st}
        if cache and st.get("valid_json"):
            cache.put(k, ans)
        record(i, ans)

    workers = max(1, int(getattr(llm, "parallel", 1) or 1))
    if workers == 1:
        for t in todo:
            one(*t)
    else:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futures = [ex.submit(one, *t) for t in todo]
            for f in as_completed(futures):
                f.result()                           # re-raises a fatal provider error
    return done


def verify_on_page(quote: str, u: Unit, page_text: dict[int, str], region_text) -> str:
    if not u.table_id:
        ver = check_quote(quote, page_text.get(u.page, ""))
        if ver == "unverified" and region_text and u.bbox:
            ver = check_quote(quote, region_text(u.page, u.bbox))
        return ver
    # A table row: every " | " part must be inside one of the row's cells, on the page or in that cell's box.
    worst = "verbatim"
    for part in [p.strip() for p in quote.split(" | ") if p.strip()]:
        best = "unverified"
        for c in u.cells:
            if key(part) not in key(c["text"]):
                continue
            ver = check_quote(part, page_text.get(c["page"], ""))
            if ver == "unverified" and region_text and c.get("bbox"):
                ver = check_quote(part, region_text(c["page"], c["bbox"]))
            if ver != "unverified":
                best = ver
                break
        if best == "unverified":
            return "unverified"
        if best != "verbatim":
            worst = best
    return worst


def validate(raw: dict, wins: list[list[Unit]], page_text: dict[int, str], region_text=None,
             page_score: dict[int, float] | None = None) -> tuple[list[dict], dict]:
    """Model answers -> accepted items (with their unit), plus counts of what was dropped and why."""
    page_score = page_score or {}
    st = {"returned": 0, "bad_unit": 0, "unit_corrected": 0, "quote_not_in_window": 0, "not_on_page": 0, "duplicate": 0,
          "threshold_kept": 0, "threshold_dropped": 0, "invalid_json_windows": 0, "failed_windows": 0, "split_windows": 0, "model_s": 0.0,
          "cached_windows": 0, "skipped_windows": 0, "heading": 0, "running_line": 0, "introduction_only": 0, "with_lead_in": 0, "model_mandatory_not_used": 0, "informational": 0}
    out, seen = [], set()
    for i in sorted(raw, key=int):
        ans = raw[i]
        st["model_s"] += ans["stats"].get("wall_s", 0.0)
        st["split_windows"] += bool(ans["stats"].get("splits"))
        st["cached_windows"] += bool(ans["stats"].get("cached"))
        st["skipped_windows"] += bool(ans["stats"].get("skipped"))
        if ans["stats"].get("error"):
            st["failed_windows"] += 1
        elif not ans["stats"].get("valid_json", True):
            st["invalid_json_windows"] += 1
        w = wins[int(i)]
        by_id = {u.uid: u for u in w}
        for it in ans["items"]:
            st["returned"] += 1
            quote = re.sub(r"\s+", " ", str(it.get("quote", ""))).strip()
            u = by_id.get(str(it.get("unit", "")).strip("[] "))
            if u is None:
                st["bad_unit"] += 1
            if u is None or check_quote(quote, u.text) == "unverified":
                other = next((x for x in w if check_quote(quote, x.text) != "unverified"), None) if len(quote) >= 15 else None
                if other is None:
                    st["quote_not_in_window"] += 1
                    continue
                if u is not None:
                    st["unit_corrected"] += 1
                u = other
            k = key(quote)
            if len(k) < 15 or k in seen:
                st["duplicate"] += len(k) >= 15
                continue
            if u.kind == "heading":                    # a heading names a topic; it asks nothing of the bidder
                st["heading"] += 1
                continue
            if u.running:
                st["running_line"] += 1
                continue
            if quote.endswith(":"):                    # an introduction ("…as follows:") travels with the items under it
                st["introduction_only"] += 1
                continue
            ver = verify_on_page(quote, u, page_text, region_text)
            if ver == "unverified":
                st["not_on_page"] += 1
                continue
            seen.add(k)
            lead = None
            if u.lead:
                lv = check_quote(u.lead["text"], page_text.get(u.lead["page"], ""))
                if lv == "unverified" and region_text and u.lead.get("bbox"):
                    lv = check_quote(u.lead["text"], region_text(u.lead["page"], u.lead["bbox"]))
                if lv != "unverified":
                    lead = {**u.lead, "verification": lv}
                    st["with_lead_in"] += 1
            th = it.get("threshold") if isinstance(it.get("threshold"), dict) else None
            normalized = None
            if th and th.get("operator") in OPERATORS:
                if check_numbers([th.get("value"), th.get("value_max")], quote):
                    normalized = {"operator": th["operator"], "value": th.get("value"), "value_max": th.get("value_max"),
                                  "unit": th.get("unit"), "date_anchor": None}
                    st["threshold_kept"] += 1
                else:
                    st["threshold_dropped"] += 1
            mod = item_modality(quote, lead["text"] if lead else None)
            if mod == "unknown" and it.get("modality") == "informational":
                mod = "informational"
            st["model_mandatory_not_used"] += mod != "mandatory" and it.get("modality") == "mandatory"
            st["informational"] += mod == "informational"
            out.append({"unit": u, "quote": quote, "verification": ver, "lead": lead,
                        "category": it.get("category") if it.get("category") in CATEGORIES else "other",
                        "modality": mod,
                        "disqualifying": bool(REJECTION.search(quote)), "normalized": normalized,      # the words decide (KI-27), not the model
                        "proof_required": [p.strip()[:200] for p in it.get("proof_required") or [] if isinstance(p, str) and p.strip()][:10],
                        "score": page_score.get(u.page, 1.0)})
    st["model_s"] = round(st["model_s"], 1)
    return out, st


def merge(rule_items: list[dict], model_items: list[dict], tender_id: str, version_id: str, run_id: str) -> tuple[list[dict], dict]:
    """Rule items confirmed or enriched by the model, plus model-only items; ordered by page and position."""
    st = {"confirmed_rule_items": 0, "model_only": 0, "category_agrees": 0, "category_changed": 0}
    rules = [(key(r["sources"][0]["quote"] if r.get("sources") else r["text"]), r) for r in rule_items]   # the item, not its lead-in
    for r in rule_items:
        r.setdefault("found_by", ["rules"])
    out = list(rule_items)
    for m in model_items:
        mk = key(m["quote"])
        hits = [(rk, r) for rk, r in rules if rk and (rk in mk or (len(mk) >= 25 and mk in rk))]
        if hits:
            for rk, r in hits:
                if "model" not in r.get("found_by", ["rules"]):
                    r["found_by"] = ["rules", "model"]
                    st["confirmed_rule_items"] += 1
                    same = r["category"] == m["category"]
                    st["category_agrees" if same else "category_changed"] += 1
                    if m["category"] != "other":
                        r["category"], r["attribute"] = m["category"], f"obligation.{m['category']}"
                    if r["modality"] == "unknown":
                        r["modality"] = m["modality"]
                    r["disqualifying"] = r["disqualifying"] or m["disqualifying"]
                    r["proof_required"] = r["proof_required"] or m["proof_required"]
                    r["normalized"] = r["normalized"] or (m["normalized"] if mk in rk else None)
                    r["confidence"] = confidence(r["sources"][0]["verification"], m["score"], True)
            continue
        u: Unit = m["unit"]
        lead = m.get("lead")
        lead_src = [{"document_version_id": version_id, "page": lead["page"], "bbox": lead.get("bbox"), "block_id": lead.get("block_id"),
                     "table_id": None, "row": None, "quote": lead["text"], "verification": lead["verification"], "source_url": None}] if lead else []
        out.append({
            "requirement_id": str(uuid.uuid4()), "tender_id": tender_id, "category": m["category"],
            "subcategory": (" > ".join(u.section_path))[:300] or None, "attribute": f"obligation.{m['category']}",
            "text": context.with_lead(lead["text"], m["quote"]) if lead else m["quote"], "normalized": m["normalized"],
            "modality": m["modality"], "disqualifying": m["disqualifying"],
            "marks": None, "proof_required": m["proof_required"], "response_scheme": None, "order_key": None,
            "sources": [{"document_version_id": version_id, "page": u.page, "bbox": u.bbox, "block_id": u.block_id, "table_id": u.table_id,
                         "row": u.row, "quote": m["quote"], "verification": m["verification"], "source_url": None}] + lead_src,
            "confidence": confidence(m["verification"], m["score"], None), "needs_review": True, "review_status": "pending",
            "run_id": run_id, "found_by": ["model"]})
        rules.append((mk, out[-1]))                  # a later overlapping model quote confirms this one, not a duplicate
        st["model_only"] += 1
    def pos(r):
        s = r["sources"][0] if r["sources"] else {}
        return (s.get("page") or 0, (s.get("bbox") or [0, 0])[1])
    out.sort(key=pos)
    for n, r in enumerate(out):
        r["order_key"] = f"{pos(r)[0]:04d}.{n:05d}"
        r["run_id"] = run_id
    return out, st


def extract(llm, cdr: dict, page_text: dict[int, str], tender_id: str, run_id: str, wins: list[list[Unit]],
            rule_items: list[dict], region_text=None, done: dict | None = None,
            on_window: Callable[[int, dict], None] | None = None, cache: AnswerCache | None = None) -> tuple[list[dict], dict]:
    t0 = time.perf_counter()
    raw = run_windows(llm, wins, done, on_window, cache)
    scores = {p["page"]: p["quality"]["score"] for p in cdr["pages"]}
    accepted, vst = validate(raw, wins, page_text, region_text, scores)
    items, mst = merge(rule_items, accepted, tender_id, cdr["document_version_id"], run_id)
    by_cat: dict[str, int] = {}
    for i in items:
        by_cat[i["category"]] = by_cat.get(i["category"], 0) + 1
    return items, {"windows": len(wins), **vst, "accepted": len(accepted), **mst, "items": len(items), "by_category": by_cat,
                   "rule_items": len(rule_items), "seconds": round(time.perf_counter() - t0, 1)}

