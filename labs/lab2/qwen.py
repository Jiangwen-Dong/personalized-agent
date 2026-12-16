"""Optional CUDA inference from a cached Qwen checkpoint. No model downloads."""

import json

from .loop import _unique_keys
from .models import proposal, text


MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
REVISION = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"


def template_messages(messages):
    """Qwen expects a system role and nested argument objects in its chat template."""
    history = []
    for message in messages:
        if message["role"] == "developer":
            history.append({"role": "system", "content": message["content"]})
        elif "tool_calls" in message:
            fn = message["tool_calls"][0]["function"]
            call = {"name": fn["name"], "arguments": json.loads(fn["arguments"])}
            history.append({"role": "assistant", "tool_calls": [{"type": "function", "function": call}]})
        else:
            history.append(message)
    return history


def parse_reply(raw, call_id):
    """Accept exactly one complete tagged call. Plain JSON stays ordinary text."""
    start, end = "<tool_call>", "</tool_call>"
    raw = raw.strip()
    if start not in raw and end not in raw:
        return text(raw)
    if not (raw.startswith(start) and raw.endswith(end)):
        return None
    try:
        fn = json.loads(raw[len(start):-len(end)], object_pairs_hook=_unique_keys)
    except (ValueError, RecursionError):
        return None
    if not isinstance(fn, dict) or set(fn) != {"name", "arguments"}:
        return None
    return proposal(call_id, fn["name"], json.dumps(fn["arguments"]))


def load_model(generations):
    """Load once and reuse the same model across successive turns."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("Qwen mode requires a CUDA GPU with BF16 support.")
    options = dict(revision=REVISION, local_files_only=True, trust_remote_code=False)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, **options)
    model = AutoModelForCausalLM.from_pretrained(
        MODEL, dtype=torch.bfloat16, use_safetensors=True, **options
    ).to("cuda").eval()

    @torch.inference_mode()
    def respond(messages, tools):
        inputs = tokenizer.apply_chat_template(
            template_messages(messages), tools=tools or None, add_generation_prompt=True,
            return_dict=True, return_tensors="pt",
        ).to("cuda")
        tokens = model.generate(
            **inputs, do_sample=False, max_new_tokens=160, temperature=None, top_p=None, top_k=None,
        )
        size = inputs.input_ids.shape[1]
        output = tokens[0, size:].tolist()
        complete = bool(output) and output[-1] == tokenizer.eos_token_id
        raw = tokenizer.decode(output[:-1] if complete else output)
        generations.append({"input_tokens": size, "output_tokens": len(output), "raw": raw})
        if not complete:
            return None
        return parse_reply(raw, f"c{len(messages) // 2}")

    return respond
