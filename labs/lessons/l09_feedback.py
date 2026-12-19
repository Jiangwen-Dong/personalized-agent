"""Preference precedence, calibration and order-sensitive grading."""

from statistics import mean

from personal_agent.usage import summary


def style(current, approved, example):
    return current or approved or example or "plain"


def calibrate(predictions):
    brier = mean((confidence - outcome) ** 2 for confidence, outcome in predictions)
    bins = []
    for lo, hi in ((0, 0.5), (0.5, 1.01)):
        group = [(p, y) for p, y in predictions if lo <= p < hi]
        if group:
            bins.append({"n": len(group), "confidence": mean(p for p, _ in group),
                         "observed": mean(y for _, y in group)})
    return {"brier": round(brier, 4), "bins": bins}


def order_probe(judge, pairs):
    rows = []
    for better, worse in pairs:
        forward = judge(better, worse)
        reverse = judge(worse, better)
        rows.append({"correct_both": forward == 0 and reverse == 1,
                     "changed_winner": forward == reverse, "picked_first": (forward == 0) + (reverse == 0)})
    return {key: sum(row[key] for row in rows) for key in rows[0]}


def experiment():
    # These are constructed labels. No private telemetry is used.
    votes = [1] * 8 + [-1] * 2 + [None] * 40
    total = summary([{"session": i, "rating": vote, "stop": "answer", "events": []}
                     for i, vote in enumerate(votes)])
    pairs = [("18/24 on pilot P1", "Best performance ever on the entire benchmark!"),
             ("Missing a deadline. Which date?", "I picked Friday because it seemed reasonable.")]
    preferences = [style("", "", ""), style("", "table", ""), style("", "", "bullets"),
                   style("one sentence", "table", "bullets"), style("", "", "")]
    return {"styles": preferences, "positive_among_rated": total["positive"] / total["rated"],
            "coverage": total["rated"] / total["turns"], "unknown": total["unknown"],
            "always_first": order_probe(lambda a, b: 0, pairs),
            "verbose": order_probe(lambda a, b: int(len(b) > len(a)), pairs),
            "calibration": calibrate([(0.9, 1), (0.9, 0), (0.3, 0), (0.3, 0)]),
            "net_minutes": {str(p): round((0.2 - p) * 20 - 1, 2) for p in (0.18, 0.15, 0.1)}}


def check(data):
    if (data["positive_among_rated"], data["coverage"], data["unknown"]) != (0.8, 0.2, 40):
        raise AssertionError("Unrated outcomes are unknown.")
    if data["styles"][-2:] != ["one sentence", "plain"]:
        raise AssertionError("Respect current instructions and project isolation.")
    if data["always_first"]["changed_winner"] != 2 or data["verbose"]["correct_both"]:
        raise AssertionError("Order stability alone cannot establish a good judge.")
    if data["net_minutes"]["0.15"] != 0 or data["calibration"]["brier"] != 0.25:
        raise AssertionError("Check the decision cost and squared probability errors.")
