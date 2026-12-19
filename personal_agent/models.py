"""Model boundary. The offline guide, tests and local Qwen all speak the same protocol."""

from dataclasses import dataclass
import json
import re
from typing import Optional


MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
REVISION = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"


@dataclass(frozen=True)
class Generation:
    text: str
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    complete: bool = True


class Cancelled(Exception):
    pass


class ModelError(Exception):
    pass


def unique(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("Duplicate fields.")
    return out


def reject_number(value):
    raise ValueError("Invalid JSON number.")


def parse(raw):
    """A complete, single tagged object is the only executable proposal."""
    start, end = "<tool_call>", "</tool_call>"
    raw = raw.strip()
    if not raw or len(raw) > 16000:
        raise ValueError("Invalid reply size.")
    if start not in raw and end not in raw:
        return raw
    if not (raw.startswith(start) and raw.endswith(end)):
        raise ValueError("Mixed or partial proposal.")
    obj = json.loads(raw[len(start):-len(end)], object_pairs_hook=unique, parse_constant=reject_number)
    if (not isinstance(obj, dict) or set(obj) != {"name", "arguments"}
            or not isinstance(obj["arguments"], dict) or not isinstance(obj["name"], str)
            or not re.fullmatch("[a-z_]{1,48}", obj["name"])):
        raise ValueError("Invalid proposal.")
    return obj


def proposal(name, **arguments):
    return Generation("<tool_call>" + json.dumps({"name": name, "arguments": arguments}) + "</tool_call>")


class Guide:
    """Deterministic examples for exploring the UI with no weights or network."""

    name = "Offline guide"

    def generate(self, messages, tools, cancel):
        last = messages[-1]
        if last["role"] == "tool":
            result = json.loads(last["content"])
            if "result" in result:
                return Generation(f"The result is **{result['result']}**.")
            if "checklist" in result:
                return Generation("Your checklist is ready. Check off each step as you finish it.")
            if "start" in result:
                return Generation(f"The earliest opening is **{result['start']}–{result['end']}**.")
            if result.get("sources"):
                return Generation("\n\n".join(f"[{s['id']}] {s['text']}" for s in result["sources"]))
            return Generation({"no_fit": "No uninterrupted slot fits.", "no_match": "No matching facts found."}
                              .get(result["status"], "Check the format and try again."))
        text = last["content"].strip()
        available = {t["function"]["name"] for t in tools}
        expr = re.sub(r"^calculate\s+", "", text, flags=re.I)
        if re.fullmatch(r"[0-9.()+*/ \-]+", expr):
            return proposal("calculate", expression=expr)
        match = re.fullmatch(r"slot (\d+) (\d\d:\d\d)-(\d\d:\d\d) busy (.+)", text, re.I)
        if match:
            minutes, start, end, busy = match.groups()
            return proposal("find_slot", start=start, end=end, minutes=int(minutes),
                            busy=[] if busy == "none" else busy.replace(",", " ").split())
        if text.lower().startswith("remember ") and "=" in text:
            if "propose_memory" not in available:
                return Generation("Turn on project memory in Context first.")
            key, value = text[9:].split("=", 1)
            return proposal("propose_memory", key=key.strip(), value=value.strip())
        if text.lower().startswith(("search ", "recall ")):
            if "search" not in available:
                return Generation("Attach a text note or enable project memory in Context first.")
            return proposal("search", query=text.split(maxsplit=1)[1])
        if text.lower().startswith(("plan ", "next step")):
            if "read_plan" in available:
                return proposal("read_plan")
            if text.lower().startswith("plan "):
                title = text[5:][:100]
                return proposal("create_plan", title=title,
                                steps=["Define the outcome for " + title, "Collect the required inputs",
                                       "Draft a first version", "Review it against the outcome"])
            return Generation("Start with Plan followed by your goal.")
        return Generation("The offline guide supports **Plan a project**, **Calculate 18/24*100**, "
                          "**Slot 45 09:00-12:00 busy 09:30-10:00**, **Remember color = green**, "
                          "and **Search color**. Start with Qwen for free-form conversation.")


class Qwen:
    """One cached checkpoint, one device, bounded input, no remote model code."""

    name = "Qwen2.5 · 1.5B"

    def __init__(self, max_new_tokens=384):
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
            raise ModelError("Select a CUDA device with BF16 support.")
        options = dict(revision=REVISION, local_files_only=True, trust_remote_code=False)
        self.tokenizer = AutoTokenizer.from_pretrained(MODEL, **options)
        self.model = AutoModelForCausalLM.from_pretrained(
            MODEL, dtype=torch.bfloat16, use_safetensors=True, **options
        ).to("cuda").eval()
        self.max_new_tokens = max_new_tokens

    def generate(self, messages, tools, cancel):
        import torch
        from transformers import StoppingCriteria, StoppingCriteriaList

        end_call = self.tokenizer.encode("</tool_call>", add_special_tokens=False)

        class Stop(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                # Stop decoding at the first closing tag. A later action must see the
                # actual observation. The parser still rejects mixed or malformed text.
                return cancel.is_set() or bool((input_ids[0, -len(end_call):] == boundary).all())

        # Prevent ordinary text from creating new chat-template role delimiters.
        history = [{**m, "content": m["content"].replace("<|", "< |")} if "content" in m else m
                   for m in messages]
        if history[-1].pop("lookup_hint", False):
            history[-1]["content"] += "\n(First use search to look up the relevant approved context.)"
        if history[-1].pop("math_hint", False):
            history.append({"role": "user", "content": "Use the retrieved numbers. For any arithmetic, call calculate now."})
        inputs = self.tokenizer.apply_chat_template(
            history, tools=tools or None, add_generation_prompt=True, return_dict=True, return_tensors="pt",
        )
        size = inputs.input_ids.shape[1]
        if size + self.max_new_tokens > 8192:
            raise ModelError("The context is too long. Shorten the request or start a fresh chat.")
        boundary = torch.tensor(end_call, device="cuda")
        with torch.inference_mode():
            tokens = self.model.generate(
                **inputs.to("cuda"), do_sample=False, max_new_tokens=self.max_new_tokens,
                temperature=None, top_p=None, top_k=None, stopping_criteria=StoppingCriteriaList([Stop()]),
            )
        if cancel.is_set():
            raise Cancelled()
        output = tokens[0, size:].tolist()
        complete = bool(output) and output[-1] == self.tokenizer.eos_token_id
        raw = self.tokenizer.decode(output[:-1] if complete else output)
        ended_call = raw.strip().endswith("</tool_call>")
        return Generation(raw, size, len(output), complete or ended_call)
