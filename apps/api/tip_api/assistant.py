"""D-018: find words inside a tender's documents, and answer a question from them with the passages quoted.

Search is PostgreSQL full text over the same passages the evidence library uses (library.chunks_from_cdr), so a
tender's documents are indexed when they are read, and older tenders on first search. No model is involved.

Questions go to the AI provider chosen under Administration, with the 8 passages that best match the question. The
model must answer only from them, give the direct answer first in one sentence ("short_answer") and the related
details after it, and copy each quote it relies on. Every quote is checked against its passage here,
in code: a quote that is not in the passage is dropped, and an answer left with no checked quote is shown as
"not supported by the documents". The answer is labelled as AI and links to the page of every passage.

7 Dec 2026 (contract 1.17.0): friendlier. A greeting, thanks or "what can you do?" gets a short warm reply written here
(status "chat", no AI call, no tender facts). The model writes like a helpful colleague and suggests up to 3 follow-up
questions; "not found" says so kindly and suggests what to ask instead.
"""
import json
import os
import re
import time

import httpx
from sqlalchemy import text

from . import library
from .db import one, rows

PASSAGES = 8
ANSWER_SYSTEM = """You are ClearBid's assistant: a friendly, helpful colleague who answers questions about ONE tender for a
bid team in India. Write warmly and naturally, like a person explaining to a teammate, in plain words. No jargon, no
"based on the passages", no "the document states". Never say "passages" to the person: say "this tender's documents".
You get numbered passages taken from the tender's documents (RFP, GeM bid, corrigenda, pre-bid replies).
Rules:
- Use ONLY the passages for facts. If they do not answer the question, set "found" to false and say kindly, in one or two
  sentences, what you could not find and what the person could ask instead.
- "short_answer" is ONE sentence (at most 30 words) that answers exactly what was asked, first and directly:
  the figure, date, yes or no, or name itself. Example: "The EMD is Rs 5,00,000, payable by bank guarantee [3]."
- "answer" then gives the related details (conditions, exceptions, documents needed, changes by corrigenda), without
  repeating the short answer. Write plainly: at most 120 words. Use short lines starting with "- " when listing several things.
- After each sentence that states a fact, put the passage number in square brackets, like [2].
- In "citations", for every passage you used, copy the exact words (8 to 40 words) from that passage that support the answer.
- Never invent numbers, dates, amounts, names or clause numbers. Copy them exactly as written.
- If passages disagree (for example a corrigendum or a pre-bid reply changes the RFP), say so and prefer the later document.
- "follow_ups": up to 3 short questions (at most 12 words each) the person would likely ask next, which these passages can answer.
Reply with JSON only: {"found": true, "short_answer": "...", "answer": "...", "citations": [{"passage": 1, "quote": "..."}],
"follow_ups": ["...?"]}"""

STARTERS = ["What is the EMD and how is it paid?", "What are the key dates?", "What turnover and experience are needed?",
            "Which documents must be uploaded with the bid?", "What could get the bid rejected?"]
_HELLO = r"(hi+|hello+|hey+|hiya|yo|namaste|namaskar|vanakkam|good\s+(morning|afternoon|evening|day))"
_SMALL = [
    ("hello", re.compile(rf"^{_HELLO}(\s+(there|team|clearbid|bot|ai))?[\s!.,]*$", re.I)),
    ("thanks", re.compile(r"^(thanks?( a lot| so much)?|thank you( so much)?|thx|ty|tq|great|awesome|nice|cool|perfect|super|ok(ay)?|got it|"
                          r"good job|well done)[\s!.,]*(thanks?|thank you)?[\s!.,]*$", re.I)),
    ("bye", re.compile(r"^(bye+|good\s*bye|see you|see ya|that'?s all|done for now|good night)[\s!.,]*$", re.I)),
    ("help", re.compile(r"^(help|help me|what can you do|what do you do|who are you|what are you|how (do|can) (i|you) (use|help)( this| you| me)?|"
                        r"how does this work)[\s?!.,]*$", re.I)),
]


def small_talk(question: str, name: str | None = None) -> dict | None:
    """A greeting, thanks, goodbye or "what can you do?" answered warmly here, without the AI and without tender facts."""
    q = " ".join((question or "").split())
    if len(q) > 60:
        return None
    kind = next((k for k, rx in _SMALL if rx.match(q)), None)
    if not kind:
        return None
    who = f" {name.split()[0]}" if name and name.split() else ""
    lead, more = {
        "hello": (f"Hi{who}! 👋 I've read this tender's documents and I'm happy to help.",
                  "Ask me anything about it, in your own words: the EMD, dates, eligibility, documents to submit, or what could get the bid rejected. "
                  "Every answer shows the page it comes from."),
        "thanks": ((f"You're welcome{who}! 😊" if re.match(r"(?i)th|ty|tq", q) else f"Great{who}! 👍"),
                   "Ask me anything else about this tender whenever you like."),
        "bye": (f"Bye{who}! Good luck with the bid. 👋", "Your questions and answers stay here, so you can pick up where you left off."),
        "help": ("I answer questions about this tender, using only its own documents.",
                 "- Ask in your own words, for example \"how much is the EMD?\"\n- I give the direct answer first, then the details\n"
                 "- Each fact links to its page, so you can check it\n- If the documents don't say, I tell you instead of guessing"),
    }[kind]
    return {"status": "chat", "short_answer": lead, "answer": more, "citations": [], "dropped_quotes": 0,
            "follow_ups": STARTERS[:3] if kind != "bye" else []}


def _follow_ups(raw, question: str, limit: int = 3) -> list[str]:
    out = []
    for f in raw if isinstance(raw, list) else []:
        f = " ".join(str(f).split()).strip()
        if 6 <= len(f) <= 100 and _norm(f) != _norm(question) and f not in out:
            out.append(f if f.endswith("?") else f + "?")
    return out[:limit]


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def ensure_indexed(c, org_id: str, tender_id: str) -> int:
    """Index the tender's read documents that are not indexed yet (tenders read before D-018). Returns passages added."""
    n = 0
    for r in rows(c, """SELECT DISTINCT ON (cd.document_version_id) cd.document_version_id AS v, cd.payload
                        FROM canonical_document cd JOIN document_version v ON v.id = cd.document_version_id
                        JOIN document d ON d.id = v.document_id
                        WHERE d.tender_id = :t AND NOT EXISTS (SELECT 1 FROM evidence_chunk e WHERE e.document_version_id = v.id
                                                               AND e.index_version = :i)
                        ORDER BY cd.document_version_id, cd.created_at DESC""", t=tender_id, i=library.INDEX_VERSION):
        cdr = dict(r["payload"] or {})
        cdr["document_version_id"] = str(r["v"])
        n += library.index(c, org_id, cdr)
    return n


def _versions(c, tender_id: str) -> list[str]:
    """The current version of each of the tender's documents."""
    return [str(r["id"]) for r in rows(c, """SELECT v.id FROM document_version v JOIN document d ON d.id = v.document_id
                                             WHERE d.tender_id = :t AND NOT EXISTS (SELECT 1 FROM document_version n
                                                                                    WHERE n.supersedes_version_id = v.id)""", t=tender_id)]


def search(c, tender_id: str, q: str, limit: int = 30) -> list[dict]:
    """Passages of the tender's documents that match q (all words first; if none, any of the distinctive words)."""
    q = (q or "").strip()[:300]
    vids = _versions(c, tender_id)
    if not q or not vids:
        return []
    sql = """SELECT e.id, e.document_version_id, e.page, e.bbox, v.filename, d.doc_type,
               ts_headline('english', e.text, {fn}('english', :q), 'StartSel=[[, StopSel=]], MaxFragments=2, MaxWords=28, MinWords=10') AS snippet,
               ts_rank_cd(e.tsv, {fn}('english', :q)) AS rank
             FROM evidence_chunk e JOIN document_version v ON v.id = e.document_version_id JOIN document d ON d.id = v.document_id
             WHERE e.document_version_id = ANY(CAST(:v AS uuid[])) AND e.tsv @@ {fn}('english', :q)
             ORDER BY rank DESC, e.page LIMIT :l"""
    hits = rows(c, sql.format(fn="websearch_to_tsquery"), q=q, v=vids, l=limit)
    if not hits:
        words = library.keywords(q, 8)
        if words:
            hits = rows(c, sql.format(fn="to_tsquery"), q=" | ".join(words), v=vids, l=limit)
    return [{"document_version_id": str(h["document_version_id"]), "filename": h["filename"], "doc_type": h["doc_type"],
             "page": h["page"], "bbox": h["bbox"], "snippet": h["snippet"], "rank": round(float(h["rank"]), 4)} for h in hits]


def passages(c, tender_id: str, question: str, k: int = PASSAGES) -> list[dict]:
    vids = _versions(c, tender_id)
    words = library.keywords(question, 12)
    if not vids or not words:
        return []
    found = rows(c, """SELECT e.id, e.document_version_id, e.page, e.bbox, e.text, v.filename, d.doc_type,
                         ts_rank_cd(e.tsv, to_tsquery('english', :q)) AS rank
                       FROM evidence_chunk e JOIN document_version v ON v.id = e.document_version_id JOIN document d ON d.id = v.document_id
                       WHERE e.document_version_id = ANY(CAST(:v AS uuid[])) AND e.tsv @@ to_tsquery('english', :q)
                       ORDER BY rank DESC, e.id LIMIT :k""", q=" | ".join(words), v=vids, k=k)
    return [{"n": i + 1, "document_version_id": str(r["document_version_id"]), "filename": r["filename"], "doc_type": r["doc_type"],
             "page": r["page"], "bbox": r["bbox"], "text": r["text"]} for i, r in enumerate(found)]


class AskError(Exception):
    pass


def provider(c, secrets) -> dict:
    """The organisation's AI settings with the key opened. Tender text goes to a remote provider only when the
    organisation already sends tender text there (requirement check or summaries switched on)."""
    from .routers.ai import PROVIDERS
    r = one(c, "SELECT * FROM ai_setting")
    if not r:
        return {"provider": "ollama", "model": PROVIDERS["ollama"]["model"], "base_url": "", "key": None}
    cfg = {"provider": r["provider"], "model": r["model"], "base_url": r["base_url"] or PROVIDERS[r["provider"]]["base_url"], "key": None}
    if r["provider"] != "ollama":
        if not (r["use_for_extraction"] or r["use_for_summaries"]):
            raise AskError("Tender text is not sent to the AI service: both uses are switched off under Administration > AI provider.")
        cfg["key"] = secrets.open(r["api_key_enc"])
        if not cfg["key"]:
            raise AskError("No API key is stored for the AI service. Enter it under Administration > AI provider.")
    return cfg


def _call(cfg: dict, system: str, user: str, timeout: float = 90) -> tuple[str, dict]:
    if cfg["provider"] == "ollama":
        url = (cfg["base_url"] or os.environ.get("TIP_OLLAMA_URL") or "http://host.docker.internal:11434").rstrip("/")
        try:
            r = httpx.post(f"{url}/api/chat", json={"model": cfg["model"], "stream": False, "format": "json", "options": {"temperature": 0},
                                                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
                           timeout=timeout)
        except httpx.HTTPError as e:
            raise AskError(f"The local model could not be reached ({type(e).__name__}). Start Ollama, or choose an AI service under Administration.")
        if r.status_code != 200:
            raise AskError(f"The local model answered HTTP {r.status_code}. Check that the model '{cfg['model']}' is pulled.")
        d = r.json()
        return (d.get("message") or {}).get("content") or "", {"prompt_tokens": d.get("prompt_eval_count"), "completion_tokens": d.get("eval_count")}
    h = {"Authorization": f"Bearer {cfg['key']}", "Content-Type": "application/json"}
    if cfg["provider"] == "sarvam":
        h["api-subscription-key"] = cfg["key"]
    body = {"model": cfg["model"], "temperature": 0, "max_tokens": 1500,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    if cfg["provider"] == "sarvam":
        body["reasoning_effort"] = None
    elif cfg["provider"] == "groq" and "gpt-oss" in cfg["model"]:
        body["reasoning_effort"] = "low"
    for attempt in range(3):
        try:
            r = httpx.post(f"{cfg['base_url'].rstrip('/')}/chat/completions", headers=h, json=body, timeout=timeout)
        except httpx.HTTPError as e:
            if attempt == 2:
                raise AskError(f"The AI service could not be reached ({type(e).__name__}).")
            time.sleep(2 ** attempt)
            continue
        if r.status_code in (429, 500, 502, 503) and attempt < 2:
            time.sleep(2 ** (attempt + 1))
            continue
        break
    if r.status_code in (401, 403):
        raise AskError("The AI service refused the key. Enter it again under Administration > AI provider.")
    if r.status_code == 402:
        raise AskError("The AI service account has no credit left.")
    if r.status_code != 200:
        raise AskError(f"The AI service answered HTTP {r.status_code}.")
    d = r.json()
    return ((d.get("choices") or [{}])[0].get("message") or {}).get("content") or "", d.get("usage") or {}


def _parse(raw: str) -> dict | None:
    raw = re.sub(r"<think>.*?</think>", "", raw or "", flags=re.S).strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        obj = json.loads(m.group(0) if m else raw)
    except (json.JSONDecodeError, AttributeError):
        return None
    return obj if isinstance(obj, dict) else None


def check(obj: dict | None, ps: list[dict]) -> dict:
    """Keep only quotes found in their passage; say whether the answer is supported."""
    by_n = {p["n"]: p for p in ps}
    if obj and not str(obj.get("answer") or "").strip() and str(obj.get("short_answer") or "").strip():
        obj = {**obj, "answer": ""}
    elif not obj or not str(obj.get("answer") or "").strip():
        return {"status": "no_answer", "answer": "The AI gave no usable answer. Try asking in other words.", "citations": []}
    cites, seen = [], set()
    for ct in obj.get("citations") or []:
        try:
            n = int(ct.get("passage"))
        except (TypeError, ValueError, AttributeError):
            continue
        p = by_n.get(n)
        quote = str(ct.get("quote") or "").strip()
        if not p or not quote or (n, quote) in seen:
            continue
        seen.add((n, quote))
        ok = len(_norm(quote)) >= 8 and _norm(quote) in _norm(p["text"])
        cites.append({"passage": n, "quote": quote[:600], "verified": ok, "document_version_id": p["document_version_id"],
                      "filename": p["filename"], "doc_type": p["doc_type"], "page": p["page"], "bbox": p["bbox"]})
    verified = [x for x in cites if x["verified"]]
    found = obj.get("found") is not False
    status = "not_found" if not found else ("supported" if verified else "unsupported")
    answer = str(obj["answer"]).strip()[:3000]
    short = re.sub(r"\s+", " ", str(obj.get("short_answer") or "")).strip()[:400]
    if found and not short:
        # A model that skips "short_answer": its first sentence is the direct answer, the rest the details.
        first, _, rest = answer.partition("\n")
        # A sentence ends at . ! ? or a [n] marker before a capital letter; not after "Rs." "No." "Cl." and similar.
        parts = re.split(r"(?<!\bRs\.)(?<!\bNo\.)(?<!\bCl\.)(?<!\bSr\.)(?<!\bvs\.)(?<=[.!?\]])\s+(?=[A-Z])", first, maxsplit=1)
        if not first.lstrip().startswith("- ") and len(parts[0]) <= 300:
            short, answer = parts[0].strip(), ((parts[1] if len(parts) > 1 else "") + ("\n" + rest if rest else "")).strip()
    if short:
        # Models often repeat the direct answer as the first detail; drop lines that only say it again.
        bare = lambda x: _norm(re.sub(r"\[\d+\]", "", x.strip().removeprefix("- ")))
        answer = "\n".join(l for l in answer.split("\n") if bare(l) != bare(short)).strip()
        # ...or open the details with a reworded copy of it ("The required EMD amount is Rs 1 Crore"): drop a first
        # sentence whose words are almost all in the direct answer.
        head, sep, tail = answer.partition("\n")
        first = re.split(r"(?<!\bRs\.)(?<!\bNo\.)(?<=[.!?\]])\s+(?=[A-Z])", head, maxsplit=1)
        stop = {"the", "a", "an", "is", "are", "of", "to", "for", "this", "tender", "required", "amount", "it", "be", "as", "per"}
        words = [w for w in bare(first[0]).split() if w not in stop]
        if words and not head.lstrip().startswith("- ") and sum(w in bare(short).split() for w in words) >= 0.8 * len(words):
            answer = ((first[1] if len(first) > 1 else "") + (sep + tail if tail else "")).strip()
    return {"status": status, "short_answer": short if found else "", "answer": answer, "citations": verified,
            "dropped_quotes": len(cites) - len(verified), "follow_ups": _follow_ups(obj.get("follow_ups"), "", 6)}


def ask(cfg: dict, question: str, ps: list[dict], history: list[dict] | None = None) -> dict:
    if not ps:
        return {"status": "not_found", "answer": "Sorry, I couldn't find anything about that in this tender's documents. "
                                                 "Try other words, or one of the questions below. If you just added a document, "
                                                 "it may still be being read.", "citations": [], "dropped_quotes": 0,
                "follow_ups": STARTERS[:3]}
    earlier = ""
    for h in (history or [])[-3:]:
        earlier += f"Earlier question: {h['question']}\nEarlier answer: {h['answer'][:400]}\n\n"
    user = (earlier + "Passages:\n" + "\n\n".join(f"[{p['n']}] ({p['filename']}, page {p['page']})\n{p['text']}" for p in ps)
            + f"\n\nQuestion: {question}")
    t0 = time.perf_counter()
    raw, usage = _call(cfg, ANSWER_SYSTEM, user)
    out = check(_parse(raw), ps)
    out["follow_ups"] = _follow_ups(out.get("follow_ups"), question)
    out.update({"provider": cfg["provider"], "model": cfg["model"], "latency_ms": round((time.perf_counter() - t0) * 1000),
                "tokens": (usage or {}).get("total_tokens") or None, "passages_used": len(ps)})
    return out
