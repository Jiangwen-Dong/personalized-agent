"""Explicit metadata export. Do not include prompts, arguments, answers or evidence."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3


def records(db):
    numbers = {}
    for chat, model, report, rating in db.execute("SELECT chat,model,report,rating FROM turns ORDER BY id"):
        row = json.loads(report)
        events = [{key: e[key] for key in ("name", "status", "ms", "bound") if key in e}
                  for e in row["events"]]
        yield {"session": numbers.setdefault(chat, len(numbers) + 1), "model": model, "rating": rating,
               "events": events, "cost": None, **{k: row[k] for k in
               ("stop", "elapsed_ms", "model_ms", "input_tokens", "output_tokens", "decisions")}}


def summary(rows):
    rows = list(rows)
    rated = sum(r["rating"] is not None for r in rows)
    return {"chats": len({r["session"] for r in rows}), "turns": len(rows), "rated": rated,
            "positive": sum(r["rating"] == 1 for r in rows), "unknown": len(rows) - rated,
            "stops": dict(Counter(r["stop"] for r in rows)),
            "event_status": dict(Counter(e["status"] for r in rows for e in r["events"]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path.home() / ".local/share/personalized-agent")
    parser.add_argument("--jsonl", action="store_true", help="Emit one metadata row per completed turn.")
    args = parser.parse_args()
    path = args.data_dir.expanduser().resolve() / "agent.sqlite3"
    if not path.is_file():
        parser.error("No saved chat database here.")
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        if args.jsonl:
            for item in records(db):
                print(json.dumps(item))
        else:
            print(json.dumps(summary(records(db)), indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
