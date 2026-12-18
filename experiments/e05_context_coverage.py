"""E-05, part 1 (deterministic): how many obligation sentences can reach the model at all?

Exhaustive windows send every page; retrieval-only sends the top-k chunks for one query per category.
Reference: sentences in RFP-BOB containing shall, must, should, mandatory or "required to". This is a proxy
for requirement-bearing text, not ground truth. It gives an upper bound on retrieval-only recall: a sentence
that never enters the context cannot be extracted. Part 2 (extraction recall with an LLM) needs labels (E-04).

Retriever: BM25 (rank-bm25). Vector retrieval belongs to E-06 (T-208, scheduled weeks 6-8) and is not used.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import DOCS, run_dir, save  # noqa: E402
from windows import page_texts, windows  # noqa: E402

from rank_bm25 import BM25Okapi  # noqa: E402

OBLIGATION = re.compile(r"\b(shall|must|should|mandatory|required to)\b", re.I)
CHUNK = 1500        # characters per retrieval chunk
QUERIES = {
    "eligibility": "eligibility criteria pre-qualification bidder must have turnover experience",
    "emd": "earnest money deposit bid security amount exemption",
    "scope": "scope of work bidder shall implement deliver integrate",
    "technical": "technical requirements solution shall support functionality",
    "commercial": "payment terms commercial price milestones",
    "proof": "documentary proof certificate copy to be submitted",
    "submission": "bid submission documents format signed sealed deadline",
    "scoring": "evaluation scoring marks technical score",
    "legal": "penalty liquidated damages termination liability indemnity",
    "metadata": "bid due date opening date validity period",
    "bom": "bill of material licenses hardware quantity",
    "other": "service provider obligations confidentiality security compliance",
}
KS = [5, 10, 20]


def sentences(texts):
    out = []
    for n, t in texts.items():
        flat = re.sub(r"\s+", " ", t)
        for s in re.split(r"(?<=[.;:?])\s+(?=[A-Z0-9(])", flat):
            if OBLIGATION.search(s) and len(s) > 25:
                out.append({"page": n, "text": s.strip()})
    return out


def main():
    texts = page_texts(DOCS["RFP-BOB"])
    sents = sentences(texts)
    full = "\n".join(texts[n] for n in sorted(texts))
    norm = lambda s: re.sub(r"\s+", " ", s)
    full_n = norm(full)

    def covered(spans):
        joined = [norm(full[a:b]) for a, b in spans]
        return sum(any(s["text"][:80] in j for j in joined) for s in sents)

    wins = windows(texts)
    exhaustive = covered([(w["start"], w["end"]) for w in wins])
    locatable = sum(s["text"][:80] in full_n for s in sents)
    step = int(CHUNK * 0.85)
    chunks = [(i, min(i + CHUNK, len(full))) for i in range(0, len(full), step)]
    bm = BM25Okapi([re.findall(r"\w+", full[a:b].lower()) for a, b in chunks])
    res = {"obligation_sentences": len(sents), "locatable_in_concatenated_text": locatable, "windows": len(wins),
           "exhaustive_covered": exhaustive, "chunks": len(chunks), "retrieval_only": {}}
    for k in KS:
        picked = set()
        for q in QUERIES.values():
            scores = bm.get_scores(re.findall(r"\w+", q.lower()))
            picked |= set(sorted(range(len(chunks)), key=lambda i: -scores[i])[:k])
        c = covered([chunks[i] for i in picked])
        res["retrieval_only"][f"top{k}"] = {"chunks_sent": len(picked), "share_of_document": round(len(picked) / len(chunks), 3),
                                            "covered": c, "coverage": round(c / locatable, 3)}
    res["exhaustive_coverage"] = round(exhaustive / locatable, 3)
    missed = []
    for k in [10]:
        picked = set()
        for q in QUERIES.values():
            scores = bm.get_scores(re.findall(r"\w+", q.lower()))
            picked |= set(sorted(range(len(chunks)), key=lambda i: -scores[i])[:k])
        joined = [norm(full[a:b]) for a, b in (chunks[i] for i in picked)]
        missed = [s for s in sents if s["text"][:80] in full_n and not any(s["text"][:80] in j for j in joined)]
    pages_missed = sorted({s["page"] for s in missed})
    res["top10_missed_pages"] = pages_missed
    out = run_dir("E-05", {"obligation_regex": OBLIGATION.pattern, "chunk_chars": CHUNK, "queries": QUERIES, "ks": KS,
                           "window_chars": 6000, "overlap": 0.15})
    save(out / "summary.json", res)
    save(out / "top10_missed_sentences.json", missed)
    print(json.dumps(res, indent=1))
    print(out)


if __name__ == "__main__":
    main()
