"""Bounded, local tools. The model receives descriptions, never the workspace."""

import ast
from collections import Counter
from decimal import Decimal, DecimalException, localcontext
import math
import re


def earliest_slot(work, busy, minutes, deadline):
    """First gap in half-open intervals measured in minutes. See Lab 1."""
    cursor, end = work
    limit = min(end, deadline)
    for start, stop in sorted(busy):
        if cursor + minutes <= min(start, limit):
            return cursor, cursor + minutes
        cursor = max(cursor, stop)
    if cursor + minutes <= limit:
        return cursor, cursor + minutes
    return None


def _time(text):
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d|24:00", text, re.ASCII):
        raise ValueError("Use 24-hour HH:MM.")
    return 60 * int(text[:2]) + int(text[3:])


def find_slot(start, end, busy, minutes):
    """No calendar access. The caller supplies the complete window and busy list."""
    begin, finish = _time(start), _time(end)
    blocks = []
    for interval in busy:
        left, right = interval.split("-")
        blocks.append((_time(left), _time(right)))
    if begin >= finish or any(a >= b for a, b in blocks):
        raise ValueError("Intervals must run forward within one day.")
    slot = earliest_slot((begin, finish), blocks, minutes, finish)
    if slot is None:
        return {"status": "no_fit"}
    a, b = (f"{n // 60:02d}:{n % 60:02d}" for n in slot)
    return {"status": "ok", "start": a, "end": b}


def calculate(expression):
    """Evaluate a small decimal expression. No eval, names, powers or calls."""
    if not re.fullmatch(r"[0-9.()+*/ \-]{1,120}", expression):
        raise ValueError("Use decimal numbers, parentheses, +, -, * or /.")
    tree = ast.parse(expression.strip(), mode="eval")

    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return Decimal(ast.get_source_segment(expression.strip(), node))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            x = visit(node.operand)
            return x if isinstance(node.op, ast.UAdd) else -x
        if isinstance(node, ast.BinOp) and type(node.op) in operations:
            return operations[type(node.op)](visit(node.left), visit(node.right))
        raise ValueError("Unsupported expression.")

    with localcontext() as ctx:
        ctx.prec, ctx.Emax, ctx.Emin = 28, 100, -100
        operations = {ast.Add: ctx.add, ast.Sub: ctx.subtract, ast.Mult: ctx.multiply, ast.Div: ctx.divide}
        value = visit(tree.body)
        return {"status": "ok", "result": format(value, "f")}


def terms(text):
    """Case-insensitive word tokens plus single-character tokens for Han text."""
    return re.findall(r"[\u3400-\u9fff]|[^\W_\u3400-\u9fff]+", text.casefold())


def rank(query, documents, limit=3):
    """BM25 over an already authorized collection, with deterministic ties."""
    words = set(terms(query))
    counts = [Counter(terms(d["text"])) for d in documents]
    sizes = [sum(c.values()) for c in counts]
    n = len(counts)
    if not words or not sum(sizes):
        return []
    avg = sum(sizes) / n
    idf = {w: math.log((n + 1) / (sum(w in c for c in counts) + 0.5)) for w in sorted(words)}
    scores = []
    for count, size in zip(counts, sizes):
        k = 1.2 * (0.25 + 0.75 * size / avg)
        scores.append(sum(weight * count[w] * 2.2 / (count[w] + k) for w, weight in idf.items()))
    order = sorted(range(n), key=lambda i: -scores[i])
    return [documents[i] for i in order if scores[i] > 0][:limit]


def documents(context):
    """Keep source ID, revision and chunk position. Never scan other workspaces."""
    for item in context["memories"] if context["memory"] else ():
        yield {"id": f"M{item['id']}.v{item['revision']}", "text": item["key"] + ": " + item["value"]}
    for note in context["notes"]:
        for start in range(0, len(note["body"]), 440):
            yield {"id": f"N{note['id']}@{start}", "text": note["name"] + "\n" + note["body"][start:start + 500]}


def string(size, description):
    return {"type": "string", "minLength": 1, "maxLength": size, "description": description}


def strings(count, size, description, minimum=0):
    return {"type": "array", "items": string(size, description), "minItems": minimum,
            "maxItems": count, "description": description}


# A deliberately small schema dialect. The same definitions drive prompts and validation.
DEFINITIONS = {
    "calculate": ("Compute arithmetic with + - * / and parentheses.", {
        "expression": string(120, "Arithmetic expression, e.g. (18/24)*100")}),
    "find_slot": ("Find the earliest free interval from a complete user-provided schedule.", {
        "start": string(5, "Window start, HH:MM"), "end": string(5, "Window end, HH:MM"),
        "busy": strings(32, 11, "Busy intervals like 09:30-10:00. Empty if explicitly free."),
        "minutes": {"type": "integer", "minimum": 1, "maximum": 1440}}),
    "search": ("Look up facts in approved project memories and attached notes by keyword.", {
        "query": string(120, "One or two important keywords from the question")}),
    "propose_memory": ("When asked to remember, draft a fact for the user to approve.", {
        "key": string(60, "Short descriptive label"), "value": string(400, "Fact to remember")}),
    "create_plan": ("Create a checklist for this chat when asked to plan work.", {
        "title": string(100, "Short plan title"),
        "steps": strings(8, 180, "Concrete actions in order, one per item", minimum=2)}),
    "read_plan": ("Check the current checklist and completed steps.", {}),
}


def validate(value, rule):
    if rule["type"] == "string":
        return (type(value) is str and rule["minLength"] <= len(value) <= rule["maxLength"]
                and bool(value.strip()) and value.isprintable())
    if rule["type"] == "integer":
        return type(value) is int and rule["minimum"] <= value <= rule["maximum"]
    if rule["type"] == "array":
        return (type(value) is list and rule["minItems"] <= len(value) <= rule["maxItems"]
                and all(validate(item, rule["items"]) for item in value))
    return False


def schema(name):
    description, fields = DEFINITIONS[name]
    return {"type": "function", "function": {
        "name": name, "description": description, "parameters": {
            "type": "object", "properties": fields, "required": list(fields), "additionalProperties": False,
        },
    }}


def valid_arguments(name, args):
    fields = DEFINITIONS[name][1]
    return (type(args) is dict and args.keys() == fields.keys()
            and all(validate(args[key], rule) for key, rule in fields.items()))


def checklist(args, previous=None):
    """A human edit may reorder finished steps. New or changed tasks start unchecked."""
    if not valid_arguments("create_plan", args):
        raise ValueError("Use a short title and 2–8 steps of up to 180 characters each.")
    steps = [s.strip() for s in args["steps"]]
    if len({s.casefold() for s in steps}) != len(steps):
        raise ValueError("Give each step a distinct name.")
    previous = previous or {}
    done = {s for s, checked in zip(previous.get("steps", []), previous.get("done", [])) if checked}
    plan = {"title": args["title"].strip(), "steps": steps, "done": [s in done for s in steps]}
    if previous.get("hidden"):
        plan["hidden"] = True
    return plan


class Toolbox:
    """One turn. Mutations are staged until the host successfully finishes the turn."""

    def __init__(self, context):
        self.context = context
        self.plan = None
        self.draft = None

    def allowed(self):
        names = ["calculate", "find_slot"]
        if self.context["memory"] or self.context["notes"]:
            names.append("search")
        if self.context["memory"] and not self.draft:
            names.append("propose_memory")
        if self.context["plan"] and not self.context["plan"].get("hidden"):
            names.append("read_plan")
        elif not self.context["plan"] and not self.plan:
            names.append("create_plan")
        return names

    def dispatch(self, name, args):
        # Check again even if the provider claims it used constrained decoding.
        if name not in self.allowed():
            return {"status": "denied"}
        fields = DEFINITIONS[name][1]
        if not valid_arguments(name, args):
            return {"status": "invalid_arguments", "expected": fields}
        try:
            if name == "calculate":
                return calculate(**args)
            if name == "find_slot":
                return find_slot(**args)
            if name == "search":
                hits = rank(args["query"], list(documents(self.context)))
                return {"status": "ok" if hits else "no_match", "sources": hits}
            if name == "read_plan":
                plan = self.context["plan"]
                todo = [s for s, done in zip(plan["steps"], plan["done"]) if not done]
                return {"status": "ok", "title": plan["title"], "remaining": todo,
                        "completed": sum(plan["done"]), "total": len(plan["steps"])}
            if name == "create_plan":
                self.plan = checklist(args)
                return {"status": "ok", "checklist": args["steps"]}
            if name == "propose_memory":
                self.draft = args
                return {"status": "needs_confirmation", "instruction": "Ask the user to review the draft."}
        except (ValueError, DecimalException, SyntaxError, RecursionError):
            return {"status": "invalid_arguments", "expected": fields}
        raise AssertionError("Missing tool implementation")
