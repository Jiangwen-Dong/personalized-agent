"""Train a rank-two residual for action selection. The base is frozen."""

import torch
from torch import nn
from torch.nn import functional as F

from labs.tiny import setup


ACTIONS = ("answer", "calculate", "search", "create_plan")
TRAIN = (
    ("explain what a list is", 0), ("hello there", 0), ("tell a short story", 0),
    ("compute the sum of 3 and 9", 1), ("calculate the invoice", 1), ("multiply two prices", 1),
    ("find my notes", 2), ("look up the project", 2), ("search the saved deadline", 2),
    ("plan my vacation", 3), ("prepare a checklist", 3), ("list steps for a report", 3),
)
TEST = (
    ("explain a project deadline", 0), ("hello from the library", 0),
    ("tell me a joke about prices", 0), ("what is a checklist", 0),
    ("calculate the sum of flight costs", 1), ("multiply recipe amounts", 1),
    ("compute tournament points", 1), ("how much is 15 plus 8", 1),
    ("find the saved venue", 2), ("look up my notes about plants", 2),
    ("search my project budget", 2), ("recall my preferred color", 2),
    ("prepare a packing checklist", 3), ("plan a community event", 3),
    ("list evacuation steps", 3), ("break down a gardening task", 3),
)


class Adapter(nn.Module):
    def __init__(self, base, rank=2):
        super().__init__()
        self.register_buffer("base", base.detach().clone())
        self.a = nn.Parameter(torch.randn(rank, base.size(1)) * 0.02)
        self.b = nn.Parameter(torch.zeros(base.size(0), rank))

    def forward(self, x):
        return F.linear(x, self.base) + F.linear(F.linear(x, self.a), self.b)


def fit(base, features, labels, steps=80, lr=0.06):
    adapter = Adapter(base)
    original = adapter.base.clone()
    optimizer = torch.optim.AdamW(adapter.parameters(), lr=lr)
    losses = []
    for _ in range(steps):
        optimizer.zero_grad(set_to_none=True)
        loss = F.cross_entropy(adapter(features), labels)
        loss.backward()
        optimizer.step()
        losses.append(round(loss.item(), 6))
    if not torch.equal(original, adapter.base):
        raise AssertionError("The frozen weights moved.")
    return adapter, losses


def score(outputs, targets, baseline):
    return {"correct": int((outputs == targets).sum()), "total": len(targets),
            "invalid": int((outputs < 0).sum()),
            "wrong_action": int(((outputs >= 0) & (outputs != targets)).sum()),
            "chat_regressions": int(((baseline == 0) & (targets == 0) & (outputs != 0)).sum())}


def experiment():
    setup()
    vocab = sorted({w for s, _ in TRAIN for w in s.split()})

    def encode(rows):
        x = torch.tensor([[float(w in text.split()) for w in vocab] for text, _ in rows])
        return x, torch.tensor([label for _, label in rows])

    x, y = encode(TRAIN)
    test, gold = encode(TEST)
    # An exact-word baseline predicts chat unless it sees the name of a tool.
    base = torch.zeros(len(ACTIONS), len(vocab))
    for i, name in enumerate(("calculate", "search", "plan"), 1):
        base[i, vocab.index(name)] = 1.0
    baseline = F.linear(test, base).argmax(1)
    adapter, losses = fit(base, x, y)
    predicted = adapter(test).argmax(1)
    return {"rank": 2, "base_entries": base.numel(), "trainable": sum(p.numel() for p in adapter.parameters()),
            "first_loss": losses[0], "last_loss": losses[-1],
            "keyword": score(baseline, gold, baseline), "adapted": score(predicted, gold, baseline),
            "errors": [text for (text, target), prediction in zip(TEST, predicted.tolist()) if target != prediction]}


def check(data):
    if data["trainable"] >= data["base_entries"] or data["first_loss"] <= data["last_loss"]:
        raise AssertionError("Check the rank and the gradient path through both factors.")
    for label in ("keyword", "adapted"):
        row = data[label]
        if row["total"] != row["correct"] + row["invalid"] + row["wrong_action"]:
            raise AssertionError("Count every decision, including ordinary chat.")
