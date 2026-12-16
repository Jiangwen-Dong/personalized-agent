"""Follow a model proposal through a bounded, read-only agent loop."""

import argparse
import json

from .loop import TOOL, run
from .models import CASES, play, replay


def main():
    parser = argparse.ArgumentParser(prog="python3 -m labs.lab2", description=__doc__)
    parser.add_argument("case", nargs="?", default="lookup", choices=CASES)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--play", action="store_true", help="Act as the model in a local session.")
    mode.add_argument("--qwen", action="store_true", help="Use cached Qwen2.5-1.5B-Instruct on CUDA.")
    parser.add_argument("--json", action="store_true", help="Print the tool schema and transcript as JSON.")
    args = parser.parse_args()
    if (args.qwen or args.play) and args.case in ("repair", "denied", "loop"):
        parser.error("Use lookup, direct, ask or no-fit. The other cases inject scripted errors.")
    if args.play and args.json:
        parser.error("Use --json with replay or Qwen mode.")
    request, grant = CASES[args.case]
    generations = []
    try:
        if args.qwen:
            from .qwen import MODEL, REVISION, load_model
            source, model = "qwen", load_model(generations)
        elif args.play:
            source, model = "learner", play
        else:
            source, model = "scripted", replay(args.case)
        result = run(model, request, allowed_day=grant)
    except (EOFError, KeyboardInterrupt):
        print("\nStopped.")
        return 0
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        parser.error(str(error))

    if args.json:
        trace = {"source": source, "tools": [TOOL] if grant else [],
                 "messages": result.messages, "stop": result.stop}
        if args.qwen:
            trace.update(model=MODEL, revision=REVISION, generations=generations)
        print(json.dumps(trace, indent=2, ensure_ascii=False))
    else:
        print(f"Lab 2 · {args.case} · {source} · fictional calendar")
        for message in result.messages:
            if "tool_calls" in message:
                call = message["tool_calls"][0]
                fn = call["function"]
                print(f"proposal   {call['id']} {fn['name']} {fn['arguments']}")
            elif message["role"] == "tool":
                print(f"result     {message['tool_call_id']} {message['content']}")
            else:
                print(f"{message['role']:10} {message['content']}")
        print(f"stop       {result.stop}")
    return 0 if result.stop == "answer" else 1


if __name__ == "__main__":
    raise SystemExit(main())
