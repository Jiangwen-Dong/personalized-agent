"""Small language models with visible units, splits and gradients."""

from collections import Counter
import math
from statistics import mean


TRAIN = ("pack a report", "pack a report", "plan a report", "plan a review", "pack a review")
VALID = ("plan a project", "pack a project")


def apply_merge(sequence, pair):
    result, i = [], 0
    while i < len(sequence):
        if tuple(sequence[i:i + 2]) == pair:
            result.append(pair[0] + pair[1])
            i += 2
        else:
            result.append(sequence[i])
            i += 1
    return result


def encode(text, merges=()):
    pieces = [bytes([b]) for b in text.encode("utf-8")]
    for pair in merges:
        pieces = apply_merge(pieces, pair)
    return pieces


def train_bpe(documents, steps):
    sequences = [encode(text) for text in documents]
    merges = []
    for _ in range(steps):
        counts = Counter(pair for seq in sequences for pair in zip(seq, seq[1:]))
        if not counts:
            break
        pair = min(counts, key=lambda p: (-counts[p], p))
        merges.append(pair)
        sequences = [apply_merge(s, pair) for s in sequences]
    return merges


def bigram_loss(train, valid):
    vocabulary = set("".join(train)) | {"<unk>", "<start>", "<end>"}

    def pairs(doc):
        tokens = ["<start>"] + [c if c in vocabulary else "<unk>" for c in doc] + ["<end>"]
        return zip(tokens, tokens[1:])

    counts = Counter(pair for doc in train for pair in pairs(doc))
    totals = Counter()
    for (a, _), count in counts.items():
        totals[a] += count
    nll = [-math.log((counts[a, b] + 1) / (totals[a] + len(vocabulary)))
           for doc in valid for a, b in pairs(doc)]
    return {"uniform": round(math.log(len(vocabulary)), 5), "bigram": round(mean(nll), 5),
            "vocabulary": len(vocabulary), "targets": len(nll)}


def softmax(logits, temperature=1):
    if temperature <= 0:
        raise ValueError("Temperature must be positive.")
    exps = [math.exp((z - max(logits)) / temperature) for z in logits]
    return [v / sum(exps) for v in exps]


def nucleus(probs, threshold):
    keep = []
    for i in sorted(range(len(probs)), key=lambda i: -probs[i]):
        keep.append(i)
        if sum(probs[j] for j in keep) >= threshold:
            break
    return keep


def experiment():
    train = list(dict.fromkeys(TRAIN))
    if set(train) & set(VALID):
        raise ValueError("Contaminated split.")
    merges = train_bpe(train, 10)
    brief = "plan a report"
    transcript = "plan a report. please plan a report. thanks."
    probe = "报告 " + brief
    small = encode(probe, merges)
    z, eps = [2.0, 1.0], 1e-5
    # Target is the first class.
    def loss(delta):
        return -math.log(softmax([z[0] + delta, z[1]])[0])

    numeric = (loss(eps) - loss(-eps)) / (2 * eps)
    analytic = softmax(z)[0] - 1
    return {"documents": len(train), "loss_nats": bigram_loss(train, VALID),
            "round_trip": b"".join(small).decode() == probe,
            "bpe": [{"bytes": len(t.encode()), "pieces": len(encode(t, merges))}
                    for t in (brief, transcript)],
            "probability": {str(t): round(softmax(z, t)[0], 4) for t in (0.5, 1, 2)},
            "nucleus": {str(t): nucleus([0.6, 0.3, 0.1], t) for t in (0.5, 0.8, 0.95)},
            "gradient": round(analytic, 6), "gradient_error": abs(analytic - numeric),
            "masked_loss": mean(x for x, use in zip([9, loss(0), 11], [False, True, False]) if use)}


def check(data):
    if data["documents"] != 4 or not data["round_trip"]:
        raise AssertionError("Deduplicate first and preserve input bytes.")
    if data["loss_nats"]["bigram"] >= data["loss_nats"]["uniform"]:
        raise AssertionError("Check transitions and smoothing on the training documents.")
    if data["gradient_error"] >= 1e-7 or not math.isclose(data["masked_loss"], math.log1p(math.exp(-1))):
        raise AssertionError("Check loss reduction and gradient sign.")
    if data["nucleus"]["0.8"] != [0, 1]:
        raise AssertionError("Keep the minimal probability prefix.")
