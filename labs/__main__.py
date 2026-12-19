"""One entry point for examples, prediction questions and local practice."""

import argparse
import json
from pathlib import Path

from .course import LESSONS, copy_reference, execute, practice_path


def predict(lesson):
    print(lesson.question)
    for i, option in enumerate(lesson.choices, 1):
        print(f"  {i}. {option}")
    try:
        choice = input("Prediction (1–3, q to pause) > ").strip()
    except (EOFError, KeyboardInterrupt):
        return False
    if choice not in ("1", "2", "3"):
        return False
    print("Correct." if int(choice) == lesson.correct else f"Answer {lesson.correct}.", lesson.explanation)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("number", nargs="?", type=int, help="One lesson number")
    parser.add_argument("--all", action="store_true", help="Run every standard-library experiment.")
    parser.add_argument("--with-torch", action="store_true", help="Include CPU PyTorch experiments in --all.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--quiz", action="store_true", help="Make a prediction before the experiment.")
    mode.add_argument("--init", action="store_true", help="Copy a reference experiment to local/labs.")
    mode.add_argument("--work", action="store_true", help="Test your private copy with the public checks.")
    parser.add_argument("--json", action="store_true", help="Machine-readable results.")
    parser.add_argument("--plots", action="store_true", help="Write available measurements as local SVG charts.")
    args = parser.parse_args()
    if args.with_torch and not args.all:
        parser.error("Use --with-torch with --all. A single model lesson loads PyTorch automatically.")
    if args.all and (args.number is not None or args.init or args.work or args.quiz):
        parser.error("Choose a single lab or --all.")
    if args.json and (args.init or args.quiz):
        parser.error("Use --json with an experiment.")
    if args.number is None and not args.all:
        if args.init or args.work or args.quiz or args.plots:
            parser.error("Give a lesson number.")
        catalog = {i: item.title + (" [PyTorch]" if item.torch else "") for i, item in enumerate(LESSONS, 1)}
        if args.json:
            print(json.dumps(catalog))
        else:
            for i, label in catalog.items():
                print(f"{i:2}. {label}")
            print("\nTry python3 -m labs 3 --quiz. Read docs/course.md alongside the experiments.")
        return
    if args.number is not None and not 1 <= args.number <= len(LESSONS):
        parser.error("Unknown lesson number.")
    if args.init or args.work:
        if args.number <= 2:
            parser.error("For Lab 1 use python3 -m labs.lab1 init. For Lab 2 use python3 -m labs.lab2 --play.")
        if args.init:
            print(copy_reference(args.number))
            return
        if not practice_path(args.number).is_file():
            parser.error("Create a private copy with --init first.")
    reports = {}
    for index, lesson in enumerate(LESSONS, 1):
        if not args.all and index != args.number or args.all and lesson.torch and not args.with_torch:
            continue
        if args.quiz and not predict(lesson):
            return
        try:
            data = execute(index, args.work)
        except ModuleNotFoundError as exc:
            if exc.name == "torch":
                parser.error("This lesson requires PyTorch. See docs/course.md for the model environment.")
            raise
        reports[index] = data
        if args.plots and "curves" in data:
            from .plots import charts
            charts(Path("local") / "plots", index, data["curves"])
        if not args.json:
            print(f"Lab {index} · {lesson.title} · passed")
            if not args.all:
                print(json.dumps(data, ensure_ascii=False, indent=2))
                print(f"\nSee docs/course.md and the Lab {index} practice task.")
    if args.json:
        print(json.dumps(reports, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
