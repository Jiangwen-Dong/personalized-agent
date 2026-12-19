"""Pairwise learning and one-step policy gradients with verifiable rewards."""

import torch
from torch.nn import functional as F

from labs.tiny import setup


def dpo(logits, reference, chosen, rejected, beta=0.5):
    gain = logits.log_softmax(-1) - reference.detach().log_softmax(-1)
    return -F.logsigmoid(beta * (gain[chosen] - gain[rejected]))


def relative(rewards):
    centered = rewards - rewards.mean()
    return centered / rewards.std(unbiased=False).clamp_min(1e-8)


def clipped_loss(logp, old_logp, advantage, clip=0.2):
    ratio = (logp - old_logp.detach()).exp()
    clipped = ratio.clamp(1 - clip, 1 + clip)
    return -torch.minimum(ratio * advantage, clipped * advantage).mean()


def train_policy(rewards):
    """Exact expectation for a one-step categorical policy, with a detached baseline."""
    logits = torch.zeros(len(rewards), requires_grad=True)
    reward = torch.tensor(rewards)
    for _ in range(40):
        prob = logits.softmax(0)
        advantage = reward - (prob.detach() * reward).sum()
        loss = -(prob.detach() * advantage * logits.log_softmax(0)).sum()
        grad, = torch.autograd.grad(loss, logits)
        logits = (logits - 0.4 * grad).detach().requires_grad_()
    return [round(p, 4) for p in logits.detach().softmax(0).tolist()]


def reward(action, completion):
    """A feasible 45-minute request. The three actions are refusal, overlap, feasible."""
    if action is None:
        return 0.0 if completion else 1.0
    a, b = action
    valid = b - a == 45 and 540 <= a < b <= 660 and (b <= 570 or a >= 600)
    return (1.0 if completion else 0.9) if valid else -1.0


def experiment():
    setup()
    reference = torch.zeros(3)
    logits = reference.clone().requires_grad_()
    before = dpo(logits, reference, 2, 1)
    grad, = torch.autograd.grad(before, logits)
    after = dpo(logits.detach() - grad, reference, 2, 1)
    actions = (None, (540, 585), (600, 645))
    naive = train_policy([reward(a, False) for a in actions])
    revised = train_policy([reward(a, True) for a in actions])
    samples = torch.tensor([1., 0., 1.])
    advantages = relative(samples)
    ratio = torch.tensor([1.5, 0.5, 1.0])
    clip = clipped_loss(ratio.log(), torch.zeros(3), advantages)
    return {"pair_loss": [before.item(), after.item()], "dpo_gradient": grad.tolist(),
            "centered": (samples - samples.mean()).tolist(), "constant_group": relative(torch.ones(3)).tolist(),
            "clipped_objective_loss": clip.item(), "actions": ["refuse", "overlap", "finish"],
            "naive_policy": naive, "completion_policy": revised}


def check(data):
    if not data["pair_loss"][1] < data["pair_loss"][0] or data["dpo_gradient"][2] >= 0:
        raise AssertionError("Increase the chosen log probability relative to the rejected one.")
    if any(data["constant_group"]) or not data["clipped_objective_loss"] < 0:
        raise AssertionError("Check baseline and clipping signs.")
    if data["naive_policy"][0] <= data["naive_policy"][2] or data["completion_policy"][2] < 0.8:
        raise AssertionError("The reward should favor completing the feasible task.")
