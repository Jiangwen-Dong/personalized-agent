"""Online softmax, weight quantization, batching and exact greedy speculation."""

import copy
import math
from time import perf_counter
from statistics import median

import torch
from torch.nn import functional as F

from labs.tiny import Decoder, cache_bytes, setup


def tiled(q, k, v, block=7):
    """Online attention for a single query block. No full attention matrix."""
    maximum = torch.full((len(q), 1), -torch.inf)
    total = torch.zeros_like(maximum)
    output = torch.zeros_like(q)
    for key, value in zip(k.split(block), v.split(block)):
        score = q @ key.T / math.sqrt(q.size(-1))
        new_max = torch.maximum(maximum, score.max(-1, keepdim=True).values)
        scale = torch.exp(maximum - new_max)
        weights = torch.exp(score - new_max)
        total = scale * total + weights.sum(-1, keepdim=True)
        output = scale * output + weights @ value
        maximum = new_max
    return output / total


def quantize(matrix):
    scale = matrix.abs().amax(1, keepdim=True).clamp_min(1e-9) / 127
    return (matrix / scale).round().clamp(-127, 127).to(torch.int8), scale


def verify_draft(model, prefix, draft):
    """Verify a greedy proposal in one causal pass, replacing the first mismatch."""
    logits, _ = model(torch.cat((prefix, draft), 1))
    expected = logits[:, prefix.size(1) - 1:-1].argmax(-1)
    mismatch = (expected[0] != draft[0]).nonzero()
    if not len(mismatch):
        return draft, len(draft[0])
    index = int(mismatch[0].item())
    return torch.cat([draft[:, :index], expected[:, index:index + 1]], 1), index


@torch.inference_mode()
def experiment():
    setup()
    q, k, v = torch.randn(3, 8), torch.randn(35, 8), torch.randn(35, 8)
    exact = (q @ k.T / math.sqrt(8)).softmax(-1) @ v
    model = Decoder().eval()
    compressed = copy.deepcopy(model)
    original_bytes, stored_bytes = 0, 0
    for layer in compressed.modules():
        if isinstance(layer, torch.nn.Linear):
            codes, scale = quantize(layer.weight)
            original_bytes += layer.weight.numel() * layer.weight.element_size()
            stored_bytes += codes.numel() + scale.numel() * scale.element_size()
            layer.weight.copy_(codes.float() * scale)
    rows, rates = [], []
    for length in (16, 128):
        ids = torch.randint(32, (4, length))
        fp, cache = model(ids)
        approx, _ = compressed(ids)
        rows.append({"tokens": length, "mae": float((fp - approx).abs().mean()),
                     "argmax_agreement": float((fp.argmax(-1) == approx.argmax(-1)).float().mean()),
                     "cache_bytes": cache_bytes(cache)})
        timings = {"tokens": length}
        for size in (1, 4):
            elapsed = []
            for _ in range(8):
                start = perf_counter()
                model(ids[:size])
                elapsed.append(perf_counter() - start)
            timings[f"batch {size}"] = round(size * length / median(elapsed[1:]))
        rates.append(timings)
    prefix = ids[:1, :5]
    first = model(prefix)[0][:, -1].argmax(-1, keepdim=True)
    second = model(torch.cat([prefix, first], 1))[0][:, -1].argmax(-1, keepdim=True)
    greedy = torch.cat([first, second], 1)
    draft = torch.cat((first, (second + 1) % 32), 1)
    corrected, accepted = verify_draft(model, prefix, draft)
    # The complete authorization identity belongs in the cache key.
    key = ("user-A", "orchid", 3, "tiny-v1", tuple(prefix[0].tolist()))
    prefix_cache = {key: model(prefix)[1]}
    denied = ("user-A", "orchid", 4, "tiny-v1", key[-1])
    return {"tiled_error": float((exact - tiled(q, k, v)).abs().max()), "weights_fp32": original_bytes,
            "weights_int8_plus_scale": stored_bytes, "quantization": rows,
            "accepted_tokens": accepted, "greedy_preserved": bool(torch.equal(greedy, corrected)),
            "reuse_after_scope_change": denied in prefix_cache,
            "curves": {"CPU prefill tokens per second": rates}}


def check(data):
    if data["tiled_error"] > 1e-5 or data["weights_int8_plus_scale"] >= data["weights_fp32"]:
        raise AssertionError("Check softmax rescaling and quantization scales.")
    if data["accepted_tokens"] != 1 or not data["greedy_preserved"] or data["reuse_after_scope_change"]:
        raise AssertionError("Preserve greedy decisions and scope isolation.")
