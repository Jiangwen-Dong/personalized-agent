"""Trace positions, sparse routing and a one-variable learning-rate comparison."""

import torch
from torch import nn

from labs.tiny import Decoder, Gated, batch, loss, parameters, rotary, setup


def route(x, scores, experts, capacity):
    assigned = scores.argmax(-1)
    result = torch.zeros_like(x)
    loads, dropped = [], 0
    for i, expert in enumerate(experts):
        ids = (assigned == i).nonzero().flatten()
        loads.append(ids.numel())
        dropped += max(0, len(ids) - capacity)
        kept = ids[:capacity]
        result[kept] = expert(x[kept])
    return result, loads, dropped


def compare_rate(rate):
    setup()
    model = Decoder(rope=True)
    optimizer = torch.optim.AdamW(model.parameters(), lr=rate)
    train = batch()
    valid = batch((5, 6))
    curve = []
    for i in range(21):
        if i % 4 == 0:
            with torch.no_grad():
                curve.append(round(loss(model, valid).item(), 5))
        if i < 20:
            optimizer.zero_grad(set_to_none=True)
            loss(model, train).backward()
            optimizer.step()
    return curve


def experiment():
    setup()
    q = torch.randn(2, 8)
    a = rotary(q, torch.tensor([1, 5]))
    b = rotary(q, torch.tensor([7, 11]))
    experts = nn.ModuleList([Gated(8) for _ in range(4)])
    scores = torch.eye(4).repeat(4, 1)
    x = torch.randn(16, 8)
    y, balanced, drop1 = route(x, scores, experts, capacity=4)
    skew = scores.clone()
    skew[:, 0] = 2
    _, collapsed, drop2 = route(x, skew, experts, capacity=4)
    low, high = compare_rate(0.001), compare_rate(0.01)
    # Packing records needs both a boundary-aware loss and a block causal mask.
    doc = torch.tensor([0, 0, 0, 1, 1])
    allowed = (doc[:, None] == doc[None, :]).tril()
    return {"relative_dot_error": abs((a[0] @ a[1] - b[0] @ b[1]).item()),
            "shapes": {"input": list(x.shape), "output": list(y.shape)},
            "expert_parameters": {"total": parameters(experts), "active_per_token": parameters(experts[0])},
            "balanced": balanced, "skewed": collapsed, "capacity_drops": [drop1, drop2],
            "packing": {"visible_from_first_token_in_second_doc": allowed[3].nonzero().flatten().tolist(),
                        "train_target": (doc[1:] == doc[:-1]).tolist()},
            "curves": {"Validation loss by learning rate": [
                {"tokens": i * 4 * 96, "lr 0.001": l, "lr 0.01": h} for i, (l, h) in enumerate(zip(low, high))]}}


def check(data):
    if data["relative_dot_error"] > 1e-5 or data["shapes"]["input"] != data["shapes"]["output"]:
        raise AssertionError("Check each rotary pair and expert width.")
    if data["capacity_drops"] != [0, 12] or data["balanced"] != [4] * 4:
        raise AssertionError("Capacity is per expert, even when others have spare capacity.")
    if data["packing"]["visible_from_first_token_in_second_doc"] != [3]:
        raise AssertionError("A packed sequence leaked across documents.")
    first = data["curves"]["Validation loss by learning rate"][0]
    if first["lr 0.001"] != first["lr 0.01"]:
        raise AssertionError("Hold initialization and batch fixed.")
