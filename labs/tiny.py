"""A tiny decoder for inspection on CPU. Tensor layout in attention is B,H,T,D."""

import math

import torch
from torch import nn
from torch.nn import functional as F


def setup(seed=23):
    torch.set_num_threads(1)
    torch.manual_seed(seed)


def mix(q, k, v, offset=0):
    times = torch.arange(q.size(-2), device=q.device) + offset
    future = torch.arange(k.size(-2), device=q.device) > times[:, None]
    scores = q @ k.transpose(-2, -1) / math.sqrt(q.size(-1))
    weights = scores.masked_fill(future, float("-inf")).softmax(-1)
    return weights @ v, weights


def rotary(x, position):
    """Rotate neighboring pairs by position-dependent angles."""
    width = x.size(-1)
    frequency = 10000 ** (-torch.arange(0, width, 2, device=x.device).float() / width)
    angles = position[:, None] * frequency
    a, b = x[..., 0::2], x[..., 1::2]
    c, s = angles.cos(), angles.sin()
    return torch.stack((a * c - b * s, a * s + b * c), dim=-1).flatten(-2)


class Attention(nn.Module):
    def __init__(self, width, heads, kv_heads, rope):
        super().__init__()
        if width % heads or heads % kv_heads or (rope and width // heads % 2):
            raise ValueError("Use evenly grouped heads and even rotary widths.")
        self.dim, self.groups, self.rope = width // heads, heads // kv_heads, rope
        self.q = nn.Linear(width, width, bias=False)
        self.k = nn.Linear(width, kv_heads * self.dim, bias=False)
        self.v = nn.Linear(width, kv_heads * self.dim, bias=False)
        self.out = nn.Linear(width, width, bias=False)

    def forward(self, x, position, past):
        batch, length, width = x.shape

        def split(layer):
            return layer(x).view(batch, length, -1, self.dim).transpose(1, 2)

        q, k, v = split(self.q), split(self.k), split(self.v)
        if self.rope:
            q, k = rotary(q, position), rotary(k, position)
        if past is not None:
            k, v = (torch.cat((old, new), dim=-2) for old, new in zip(past, (k, v)))
        cache = (k, v)
        keys, values = (t.repeat_interleave(self.groups, dim=1) for t in cache)
        y, _ = mix(q, keys, values, k.size(-2) - length)
        return self.out(y.transpose(1, 2).reshape(batch, length, width)), cache


class Gated(nn.Module):
    def __init__(self, width):
        super().__init__()
        self.up = nn.Linear(width, width * 4)
        self.down = nn.Linear(width * 2, width)

    def forward(self, x):
        gate, value = self.up(x).chunk(2, dim=-1)
        return self.down(F.silu(gate) * value)


class Block(nn.Module):
    def __init__(self, width, heads, kv_heads, rope):
        super().__init__()
        self.norm1, self.norm2 = nn.LayerNorm(width), nn.LayerNorm(width)
        self.attention = Attention(width, heads, kv_heads, rope)
        self.mlp = Gated(width)

    def forward(self, x, position, past):
        y, cache = self.attention(self.norm1(x), position, past)
        x = x + y
        return x + self.mlp(self.norm2(x)), cache


class Decoder(nn.Module):
    def __init__(self, vocab=32, width=32, heads=4, kv_heads=2, depth=2, rope=False):
        super().__init__()
        self.embedding = nn.Embedding(vocab, width)
        self.position = None if rope else nn.Embedding(512, width)
        self.blocks = nn.ModuleList(Block(width, heads, kv_heads, rope) for _ in range(depth))
        self.norm = nn.LayerNorm(width)
        self.head = nn.Linear(width, vocab, bias=False)

    def forward(self, ids, cache=None):
        offset = 0 if cache is None else cache[0][0].size(-2)
        if cache is not None and len(cache) != len(self.blocks):
            raise ValueError("Each layer needs one cache entry.")
        pos = torch.arange(offset, offset + ids.size(1), device=ids.device)
        x = self.embedding(ids)
        if self.position is not None:
            x = x + self.position(pos)
        updated = []
        for i, block in enumerate(self.blocks):
            x, entry = block(x, pos, None if cache is None else cache[i])
            updated.append(entry)
        return self.head(self.norm(x)), updated


def batch(projects=(1, 2, 3, 4)):
    """Generated records. Project-specific tokens appear only within their own split."""
    return torch.tensor([[0, p, 10, action, 11, p, 12, action + 3, 13]
                         for p in projects for action in (14, 15, 16)])


def loss(model, tokens):
    logits, _ = model(tokens[:, :-1])
    return F.cross_entropy(logits.flatten(0, 1), tokens[:, 1:].reshape(-1))


def cache_bytes(entries):
    return sum(t.nelement() * t.element_size() for pair in entries for t in pair)


def parameters(module):
    return sum(t.numel() for t in module.parameters())
