"""Separate candidate quality, coverage, selection and the value of revision."""

from collections import Counter
import math
import random


def coverage(p, k):
    return 1 - (1 - p) ** k


def pass_at_k(n, correct, k):
    """Without replacement from an observed candidate pool."""
    if not 0 <= correct <= n or not 1 <= k <= n:
        raise ValueError("Invalid pool.")
    return 1 - math.comb(n - correct, k) / math.comb(n, k)


def choose(candidates, verifier):
    return max(candidates, key=verifier)


def feasible(slot):
    a, b = slot
    return 540 <= a < b <= 660 and b - a == 45 and (b <= 570 or a >= 600)


def experiment():
    # Two popular answers overlap a meeting. A third candidate is feasible.
    pool = [(540, 585), (540, 585), (600, 645), (625, 670), (570, 615)]
    vote = Counter(pool).most_common(1)[0][0]
    oracle = choose(pool, feasible)
    proxy = choose(pool, lambda pair: -pair[0])
    # A deterministic simulation of revision damage vs external feedback.
    before = [pool[0], pool[2], pool[3], pool[2]]
    blind = [pool[2], pool[0], pool[3], pool[2]]
    checked = [slot if feasible(slot) else oracle for slot in before]

    def compare(after):
        pairs = [(feasible(a), feasible(b)) for a, b in zip(before, after)]
        return {"fixes": pairs.count((False, True)), "regressions": pairs.count((True, False)),
                "correct": sum(b for a, b in pairs)}

    rng = random.Random(91)
    trials = [[rng.random() < 0.6 for _ in range(5)] for _ in range(2000)]
    curves = [{"k": k, "iid": round(coverage(0.6, k), 6),
               "any": sum(any(t[:k]) for t in trials) / len(trials),
               "all": sum(all(t[:k]) for t in trials) / len(trials),
               "calls": k, "illustrative_tokens": 80 * k}
              for k in (1, 2, 3, 5)]
    return {"coverage": curves, "pool_pass_at_2": round(pass_at_k(5, sum(map(feasible, pool)), 2), 4),
            "selected": {"vote": feasible(vote), "earliest_only": feasible(proxy),
                         "checked": feasible(oracle)},
            "blind_revision": compare(blind), "checked_revision": compare(checked)}


def check(data):
    if not (data["coverage"][-1]["iid"] == 0.98976 and data["pool_pass_at_2"] == 0.4):
        raise AssertionError("Distinguish iid sampling from a fixed pool.")
    if data["selected"] != {"vote": False, "earliest_only": False, "checked": True}:
        raise AssertionError("Check overlap as well as duration and deadline.")
    if data["blind_revision"]["regressions"] != 1 or data["checked_revision"]["correct"] != 4:
        raise AssertionError("Count improvements and regressions separately.")
