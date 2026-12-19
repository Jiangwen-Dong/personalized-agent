"""Compare exact terms and a tiny supervised vector space on eligible evidence."""

from collections import Counter, defaultdict
import math

from personal_agent.tools import rank, terms


# Independent, synthetic word groups serve as labeled training examples for a five-dimensional encoder.
EXAMPLES = (
    "swim swimming pool goggles gear water", "pilot validation passed success evaluation split",
    "travel flight ticket budget finance", "orchid report paper review", "score training samples data",
)
DOCS = (
    ("A", "Swim kit", "Bring the blue goggles.", 1, True),
    ("B", "JQ71 data", "Training split uses 101 samples.", 2, True),
    ("C", "JQ71 pilot", "Validation split passed 11 of 16.", 3, True),
    ("D", "JQ71 pilot", "Old evaluation passed 12 of 16.", 1, False),
    ("E", "Pool", "Another project's access code.", 1, False),
    ("F", "Review", "Collect two paper reviews.", 1, True),
)
QUERIES = (("pool gear", {"A"}), ("JQ71", {"B", "C"}), ("validation", {"C"}), ("mountains", set()))


def chunks(mode):
    for page, (identity, section, body, revision, approved) in enumerate(DOCS, 1):
        if not approved:
            continue
        words = body.split()
        width = len(words) if mode == "section" else 3
        for start in range(0, len(words), width):
            yield {"id": identity, "revision": revision, "page": page, "section": section, "offset": start,
                   "text": section + " " + " ".join(words[start:start + width])}


def encode(text):
    counts = Counter(terms(text))
    raw = [sum(counts[t] for t in terms(group)) for group in EXAMPLES]
    length = math.sqrt(sum(x * x for x in raw)) or 1
    return [x / length for x in raw]


def dense(query, docs):
    q = encode(query)

    def score(doc):
        return sum(a * b for a, b in zip(q, encode(doc["text"])))

    return [d for d in sorted(docs, key=score, reverse=True) if score(d) > 0]


def fuse(*rankings):
    """Reciprocal rank fusion. Scores from unlike encoders need no shared scale."""
    weights, by_id = defaultdict(float), {}
    for ranking in rankings:
        for position, doc in enumerate(ranking, 1):
            key = (doc["id"], doc["offset"])
            weights[key] += 1 / (60 + position)
            by_id[key] = doc
    return [by_id[k] for k in sorted(weights, key=weights.get, reverse=True)]


def pack(docs, budget):
    packed = []
    for doc in docs:
        cost = len(terms(doc["text"]))
        if cost <= budget:
            packed.append(doc)
            budget -= cost
    return packed


def experiment():
    docs = list(chunks("section"))
    scores = {}
    for query, gold in QUERIES:
        lexical = rank(query, docs)
        vectors = dense(query, docs)
        mixed = fuse(lexical, vectors)
        reranked = sorted(mixed, key=lambda d: len(set(terms(query)) & set(terms(d["section"]))), reverse=True)
        measures = {}
        for name, result in zip(("bm25", "vectors", "fusion", "reranked"), (lexical, vectors, mixed, reranked)):
            found = [d["id"] for d in pack(result[:2], 17)]
            hits = len(set(found) & gold)
            measures[name] = {"ids": found, "recall": hits / len(gold) if gold else None,
                              "precision": hits / len(found) if found else None,
                              "abstained": not found}
        scores[query] = measures
    # A claim must be supported as a unit. One row cannot borrow another row's numerator.
    def supports(chunk):
        return all(word in terms(chunk["text"]) for word in ("validation", "11", "16"))
    support = {mode: [d["id"] for d in chunks(mode) if supports(d)] for mode in ("section", "fixed")}
    one = pack(rank("JQ71", docs), 8)
    reference = [d for d in docs if d["id"] == "C"]
    return {"queries": scores, "claim_support": support,
            "one_chunk_support": any(map(supports, one)), "reference_support": any(map(supports, reference)),
            "valid_claim": {"id": "C", "revision": 3, "page": 3, "split": "validation", "count": [11, 16]}}


def check(data):
    q = data["queries"]
    if q["pool gear"]["bm25"]["ids"] or q["pool gear"]["vectors"]["ids"] != ["A"]:
        raise AssertionError("The paraphrase needs vector evidence.")
    if q["JQ71"]["bm25"]["recall"] != 1 or q["JQ71"]["vectors"]["ids"]:
        raise AssertionError("Preserve project IDs in lexical search.")
    if any(set(r["ids"]) & {"D", "E"} for case in q.values() for r in case.values()):
        raise AssertionError("Filter eligibility before scoring.")
    if not q["mountains"]["fusion"]["abstained"] or data["claim_support"] != {"section": ["C"], "fixed": []}:
        raise AssertionError("Preserve evidence with appropriate chunk boundaries.")
    if data["one_chunk_support"] or not data["reference_support"]:
        raise AssertionError("Run the same question with reference evidence.")
