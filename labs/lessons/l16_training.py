"""Measure logical storage, microbatch equivalence and one-process parallel algebra."""

import copy
import torch
from torch.nn import functional as F

from labs.tiny import Decoder, batch, loss, parameters, setup


def nbytes(tensors):
    return sum(t.numel() * t.element_size() for t in tensors)


def gradients(model):
    return torch.cat([p.grad.flatten() for p in model.parameters()])


def experiment():
    setup()
    full = Decoder()
    split = copy.deepcopy(full)
    data = batch()
    saved = []

    def pack(t):
        saved.append(t.numel() * t.element_size())
        return t

    with torch.autograd.graph.saved_tensors_hooks(pack, lambda t: t):
        loss(full, data).backward()
    for micro in data.split(5):
        (loss(split, micro) * len(micro) / len(data)).backward()
    diff = float((gradients(full) - gradients(split)).abs().max())
    optimizer = torch.optim.AdamW(full.parameters())
    optimizer.step()
    weights = nbytes(full.parameters())
    grad = nbytes(p.grad for p in full.parameters())
    state = nbytes(t for group in optimizer.state.values() for t in group.values() if torch.is_tensor(t))
    replicas = 4
    # Two column shards in the first projection, two row shards in the second.
    x, w, v = torch.randn(3, 16), torch.randn(32, 16), torch.randn(8, 32)
    unsharded = F.linear(F.gelu(F.linear(x, w)), v)
    partial = [F.linear(F.gelu(F.linear(x, a)), b) for a, b in zip(w.chunk(2), v.chunk(2, dim=1))]
    low = F.linear(x.bfloat16(), w.bfloat16()).float()
    microbatches, stages = 6, 3
    return {"accumulation_error": diff, "tensor_parallel_sum_error": (sum(partial) - unsharded).abs().max().item(),
            "bf16_mean_abs_error": (low - F.linear(x, w)).abs().mean().item(),
            "logical_bytes": {"weights": weights, "gradients": grad, "adamw_state": state,
                              "saved_for_backward_including_aliases": sum(saved)},
            "fp32_estimate_without_adam_steps": 16 * parameters(full),
            "per_rank_estimates": {"replicated": weights + grad + state,
                                   "shard_optimizer": weights + grad + state / replicas,
                                   "shard_all": (weights + grad + state) / replicas},
            "pipeline_forward": {"microbatches": microbatches, "stages": stages,
                                 "ticks": microbatches + stages - 1, "utilization": microbatches / (microbatches + stages - 1)}}


def check(data):
    if data["accumulation_error"] > 1e-5 or data["tensor_parallel_sum_error"] > 1e-4:
        raise AssertionError("Check reduction weights and tensor shard axes.")
    m = data["logical_bytes"]
    estimated = data["fp32_estimate_without_adam_steps"]
    if not (m["weights"] == m["gradients"] and 0 <= m["adamw_state"] + 2 * m["weights"] - estimated < 4096):
        raise AssertionError("Check moment tensors and per-parameter step counters.")
    if data["pipeline_forward"]["ticks"] != 8:
        raise AssertionError("Include pipeline fill and drain time.")
