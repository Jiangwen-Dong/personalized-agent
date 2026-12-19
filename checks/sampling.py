"""An optional controlled Qwen comparison for Lab 3. No personal data or tools."""

from collections import Counter
import json
import re

from labs.lab1.checks import EXAMPLES
from personal_agent.models import Qwen


def clock(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def decode(answer):
    answer = answer.strip().upper()
    if answer == "NONE":
        return None
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", answer):
        return -1
    return 60 * int(answer[:2]) + int(answer[3:])


def verify(case, start):
    work, busy, duration, deadline, _ = case
    if start is None:
        return "No slot claimed. Check every gap."
    if start < 0:
        return "Use HH:MM or NONE."
    if start < work[0] or start + duration > min(work[1], deadline):
        return "The interval does not fit the allowed window."
    if any(start < b and start + duration > a for a, b in busy):
        return "The interval overlaps a busy period."
    return "feasible"


def prompt(case):
    work, busy, duration, deadline, _ = case
    intervals = ", ".join(f"{clock(a)}-{clock(b)}" for a, b in busy) or "none"
    return (f"Work {clock(work[0])}-{clock(work[1])}. Busy: {intervals}. Deadline {clock(deadline)}. "
            f"Find the earliest uninterrupted {duration} minutes ending by the deadline. "
            "Return only the start HH:MM or NONE if infeasible.")


def grammar(tokenizer):
    """Allow every time in a day and NONE. No schedule or reference labels are used."""
    root = {}
    for label in [clock(i) for i in range(1440)] + ["NONE"]:
        node = root
        for token in tokenizer.encode(label, add_special_tokens=False) + [tokenizer.eos_token_id]:
            node = node.setdefault(token, {})
    return root


def generate(model, messages, n, sampling=None, trie=None):
    import torch

    encoded = model.tokenizer.apply_chat_template(
        messages, add_generation_prompt=True, return_dict=True, return_tensors="pt",
    ).to("cuda")
    options = dict(do_sample=sampling is not None, max_new_tokens=24, num_return_sequences=n,
                   temperature=None, top_k=None, top_p=None)
    if sampling is not None:
        options.update(temperature=sampling[0], top_p=sampling[1])
    if trie is not None:
        def options_after_prefix(batch_id, ids):
            node = trie
            for token in ids[encoded.input_ids.size(1):].tolist():
                if token in (model.tokenizer.eos_token_id, model.tokenizer.pad_token_id):
                    return [model.tokenizer.eos_token_id]
                node = node[token]
            return list(node)

        options["prefix_allowed_tokens_fn"] = options_after_prefix
    with torch.inference_mode():
        tokens = model.model.generate(**encoded, **options)
    size = encoded.input_ids.size(1)
    answers, generated, truncated = [], 0, 0
    for output in tokens[:, size:].tolist():
        eos = model.tokenizer.eos_token_id
        length = output.index(eos) + 1 if eos in output else len(output)
        generated += length
        truncated += int(eos not in output)
        answers.append(model.tokenizer.decode(output[:length], skip_special_tokens=True).strip() if eos in output else "")
    return answers, Counter(logical_input=size * n, generated=generated, truncated=truncated)


def evaluate(model):
    import torch

    from collections import defaultdict

    totals, usage, fixes, regressions = Counter(), defaultdict(Counter), Counter(), Counter()
    trie = grammar(model.tokenizer)
    cases = []
    for i, case in enumerate(EXAMPLES):
        question = [{"role": "user", "content": prompt(case)}]
        target = case[-1][0] if case[-1] is not None else None
        free, costs = generate(model, question, 1)
        usage["free_form"] += costs
        greedy, costs = generate(model, question, 1, trie=trie)
        usage["greedy"] += costs
        initial = decode(greedy[0])
        choices = {"free_form": decode(free[0]), "greedy": initial}
        passes = {}
        for name, settings in (("sample", (0.8, 1.0)), ("cooler", (0.4, 1.0)), ("nucleus", (0.8, 0.8))):
            torch.manual_seed(17 + i)
            answers, costs = generate(model, question, 5, settings, trie)
            values = list(map(decode, answers))
            usage[name] += costs
            passes[name] = sum(value == target for value in values)
            totals[name + "_any"] += passes[name] > 0
            if name == "sample":
                choices["first"] = values[0]
                choices["vote"] = Counter(values).most_common(1)[0][0]
                feasible = [start for start in values if verify(case, start) == "feasible"]
                # Abstain as invalid if every sample is invalid. No reference answer in selection.
                choices["verified"] = min(feasible) if feasible else (None if None in values else -1)
        for name, hint in (("reflect", "Recheck your answer."), ("feedback", verify(case, initial))):
            followup = question + [{"role": "assistant", "content": greedy[0] or "Invalid response."},
                                   {"role": "user", "content": f"{hint} Reply only HH:MM or NONE."}]
            result, costs = generate(model, followup, 1, trie=trie)
            usage[name + "_extra"] += costs
            revised = decode(result[0])
            choices[name] = revised
            fixes[name] += initial != target and revised == target
            regressions[name] += initial == target and revised != target
        outcomes = {key: value == target for key, value in choices.items()}
        totals.update(outcomes)
        cases.append({"example": i + 1, "passes_out_of_five": passes, "correct": outcomes})
    return {"n": len(cases), "successes": dict(totals), "tokens": dict(usage),
            "fixes": dict(fixes), "regressions": dict(regressions), "cases": cases}


if __name__ == "__main__":
    print(json.dumps(evaluate(Qwen()), indent=2))
