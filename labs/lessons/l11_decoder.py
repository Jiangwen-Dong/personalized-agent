"""Test the causal mask, train a small decoder and reproduce a resumed update."""

from io import BytesIO

import torch

from labs.tiny import Decoder, batch, loss, mix, parameters, setup


def step(model, optimizer, tokens):
    optimizer.zero_grad(set_to_none=True)
    error = loss(model, tokens)
    error.backward()
    norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    optimizer.step()
    return float(norm)


def checkpoint_error(model, optimizer, tokens):
    buffer = BytesIO()
    torch.save({"weights": model.state_dict(), "optimizer": optimizer.state_dict()}, buffer)
    step(model, optimizer, tokens)
    buffer.seek(0)
    saved = torch.load(buffer, weights_only=True)
    clone = Decoder()
    clone.load_state_dict(saved["weights"])
    resumed = torch.optim.AdamW(clone.parameters())
    resumed.load_state_dict(saved["optimizer"])
    step(clone, resumed, tokens)
    return max((a.detach() - b.detach()).abs().max().item() for a, b in zip(model.parameters(), clone.parameters()))


def experiment():
    setup()
    q = torch.tensor([[1., 0.], [0., 1.], [1., 1.]])
    values, weights = mix(q, q, q)
    train, valid = batch(), batch((5, 6))
    model = Decoder()
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.01)
    points, norms = [], []
    for i in range(41):
        if i % 5 == 0:
            with torch.no_grad():
                points.append({"tokens": i * train.size(0) * (train.size(1) - 1),
                               "train": round(loss(model, train).item(), 5),
                               "validation": round(loss(model, valid).item(), 5)})
        if i < 40:
            optimizer.param_groups[0]["lr"] = 0.01 * min(1, (i + 1) / 5)
            norms.append(step(model, optimizer, train))
    model.eval()
    altered = valid.clone()
    altered[:, -1] = 19
    with torch.no_grad():
        diff = (model(valid)[0] - model(altered)[0]).abs()
    return {"attention": weights.tolist(), "head_output": values.tolist(), "parameters": parameters(model),
            "earlier_max_error": diff[:, :-1].max().item(), "last_change": diff[:, -1].max().item(),
            "peak_unclipped_gradient": max(norms), "resumed_step_error": checkpoint_error(model, optimizer, train),
            "curves": {"Next token loss in nats": points}}


def check(data):
    for i, row in enumerate(data["attention"]):
        if abs(sum(row) - 1) > 1e-6 or any(row[i + 1:]):
            raise AssertionError("Mask before normalizing.")
    if data["earlier_max_error"] > 1e-6 or data["last_change"] < 0.01:
        raise AssertionError("The mask leaked or the intervention had no effect.")
    curve = data["curves"]["Next token loss in nats"]
    if curve[-1]["train"] >= curve[0]["train"] / 2 or data["resumed_step_error"] > 1e-6:
        raise AssertionError("Check target shifts and optimizer state on resume.")
