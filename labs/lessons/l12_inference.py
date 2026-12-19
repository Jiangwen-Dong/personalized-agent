"""Cached and uncached generation at identical positions. Timings are CPU measurements."""

from statistics import median
from time import perf_counter_ns

import torch

from labs.tiny import Decoder, cache_bytes, setup


def estimate(layers, tokens, kv_heads, head_width, element_bytes, batch=1):
    return batch * 2 * layers * tokens * kv_heads * head_width * element_bytes


def timed(fn, repeats=9):
    fn()  # warm up
    elapsed = []
    for _ in range(repeats):
        start = perf_counter_ns()
        fn()
        elapsed.append((perf_counter_ns() - start) / 1e6)
    return round(median(elapsed), 5)


@torch.inference_mode()
def experiment():
    setup()
    model = Decoder(rope=True).eval()
    errors, latency, memory = [], [], []
    for length in (8, 32, 128, 256):
        prefix = torch.randint(32, (1, length))
        continuation = torch.randint(32, (1, 5))
        full, _ = model(torch.cat((prefix, continuation), 1))
        _, cache = model(prefix)
        current = cache
        for i in range(5):
            step, current = model(continuation[:, i:i + 1], current)
            errors.append((step - full[:, length + i:length + i + 1]).abs().max().item())
        latency.append({"tokens": length,
                        "first_ms": timed(lambda: model(prefix)[0][:, -1].argmax(-1)),
                        "cached_ms": timed(lambda: model(continuation[:, :1], cache)[0][:, -1].argmax(-1)),
                        "full_ms": timed(lambda: model(torch.cat((prefix, continuation[:, :1]), 1))[0][:, -1].argmax(-1))})
        memory.append({"tokens": length, "actual": cache_bytes(cache),
                       "estimate": estimate(2, length, 2, 8, 4), "four_heads": estimate(2, length, 4, 8, 4)})
    return {"max_logit_error": max(errors), "positions_checked": len(errors),
            "large_example_mib": estimate(32, 4096, 8, 128, 2) // 2**20,
            "curves": {"CPU median milliseconds": latency, "KV storage in bytes": memory}}


def check(data):
    if data["max_logit_error"] > 1e-4 or data["positions_checked"] != 20:
        raise AssertionError("Check cached positions and causal offsets.")
    if data["large_example_mib"] != 512:
        raise AssertionError("Both K and V are stored.")
    for row in data["curves"]["KV storage in bytes"]:
        if row["actual"] != row["estimate"] or row["four_heads"] != 2 * row["actual"]:
            raise AssertionError("Count KV heads before expanding for attention.")
