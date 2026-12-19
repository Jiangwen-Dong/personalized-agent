"""Compare tool parallelism with isolated scripted workers under the same call cap."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Finding:
    source: str
    split: str
    passed: int
    total: int


TABLES = {
    "A": Finding("A", "pilot", 18, 24),
    "B": Finding("B", "pilot", 20, 24),
    "C": Finding("C", "train", 23, 24),
}


def worker(record):
    """The worker receives only its assigned row, never the full table map."""
    return asdict(record)


def verify(rows, granted):
    if not all({"source", "split", "passed", "total"} == r.keys() for r in rows):
        return "invalid handoff"
    if any(r["source"] not in granted for r in rows):
        return "outside scope"
    if any(r != asdict(TABLES[r["source"]]) for r in rows):
        return "unsupported"
    if len({r["source"] for r in rows}) < 2:
        return "duplicate evidence"
    if len({r["split"] for r in rows}) > 1:
        return "incompatible splits"
    difference = rows[1]["passed"] / rows[1]["total"] - rows[0]["passed"] / rows[0]["total"]
    return f"{difference * 100:+.2f} percentage points"


def compare(mode, sources=("A", "B"), budget=5):
    grants = frozenset(sources)
    workers = mode == "workers"
    # Two lookups plus verification. Isolated workers each require an extra decision.
    cost = len(sources) * (1 + int(workers)) + 1
    if cost > budget:
        return {"status": "budget", "calls": 0}
    eligible = [TABLES[s] for s in sources]
    if mode == "serial":
        records = [asdict(r) for r in eligible]
    else:
        with ThreadPoolExecutor(max_workers=2) as executor:
            records = list(executor.map(worker if workers else asdict, eligible))
    ticks = (4 + 7 if mode == "serial" else 7) + (2 if workers else 0) + 1
    return {"status": verify(records, grants), "calls": cost, "simulated_ticks": ticks,
            "unique_sources": len({r["source"] for r in records})}


def experiment():
    a, b = worker(TABLES["A"]), worker(TABLES["B"])
    return {"modes": {name: compare(name) for name in ("serial", "parallel", "workers")},
            "controls": [verify([a, a], {"A", "B"}), compare("workers", ("A", "C"))["status"],
                         verify([a, b], {"A"}), verify([a, {**b, "passed": 24}], {"A", "B"}),
                         verify([a, {}], {"A"}), compare("workers", budget=4)["status"]]}


def check(data):
    modes = data["modes"]
    if {r["status"] for r in modes.values()} != {"+8.33 percentage points"}:
        raise AssertionError("Compare compatible splits in the same direction.")
    if modes["parallel"]["simulated_ticks"] >= modes["serial"]["simulated_ticks"]:
        raise AssertionError("Parallel branches overlap in the schedule.")
    if data["controls"] != ["duplicate evidence", "incompatible splits", "outside scope",
                            "unsupported", "invalid handoff", "budget"]:
        raise AssertionError("The coordinator must verify scope, provenance, compatibility and cost.")
