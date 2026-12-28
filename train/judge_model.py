"""The Telegraph judge (DeBERTa-v2 large + two-class head) in plain PyTorch, with lora-v2 deltas.

Written for this project from the public file formats. It does not use the participant kit or transformers.
check_parity.py compares it with the released ONNX graph.
"""
import json
import math
import struct
from pathlib import Path

import torch
import torch.nn.functional as Fn
from safetensors.torch import load_file, save_file
from tokenizers import Tokenizer
from torch import nn

FOUNDATION_HASH = "ec915083f2861de46875bfafee1a9c93070d81d71a91cb22689a4adb4705b726"
TOKENIZER_HASH = "8bfb874b90f3b3ea9481289bf351eef77462f0935f526ea107f53789708cc5d4"
LAYERS, HEADS, DIM, SPAN, MAX_TOKENS = 24, 16, 1024, 256, 512
TARGETS = {"attn.query": "attention.self.query_proj", "attn.key": "attention.self.key_proj",
           "attn.value": "attention.self.value_proj", "attn.out": "attention.output.dense"}


def render(prompt, truth, answer):
    return f"### Task:\n{prompt[:400]}\n\n### Reference:\n{truth[:700]}\n\n### Answer:\n{answer}"


class Tok:
    def __init__(self, path): self.t = Tokenizer.from_file(str(path)).compile()

    def __call__(self, prompt, truth, answer):
        ids = self.t.encode(render(prompt, truth, answer)).ids
        return ids if len(ids) <= MAX_TOKENS else ids[:MAX_TOKENS - 1] + [2]


def buckets(n, device):
    """Relative distance -> one of 512 learned positions; far distances share a position."""
    p = torch.arange(n, device=device)
    d = p[:, None] - p[None, :]
    a, mid = d.abs(), SPAN // 2
    far = torch.ceil(torch.log(a.clamp(min=1) / mid) / math.log((MAX_TOKENS - 1) / mid) * (mid - 1)) + mid
    return (torch.where(a <= mid, d, (far * d.sign()).long()) + SPAN).clamp(0, 2 * SPAN - 1)


class Linear(nn.Module):
    """A frozen linear layer plus an optional trained low-rank delta."""
    def __init__(self, w, b):
        super().__init__()
        self.register_buffer("w", w); self.register_buffer("b", b)
        self.A = self.B = None; self.scale = 0.0

    def add_lora(self, A, B, scale): self.A, self.B, self.scale = nn.Parameter(A), nn.Parameter(B), scale

    def forward(self, x):
        y = Fn.linear(x, self.w, self.b)
        return y if self.A is None else y + (x @ self.A @ self.B) * self.scale


class Layer(nn.Module):
    def __init__(self, w, i):
        super().__init__()
        g = lambda k: w[f"deberta.encoder.layer.{i}.{k}"]
        for name, key in TARGETS.items(): setattr(self, name.replace(".", "_"), Linear(g(key + ".weight"), g(key + ".bias")))
        self.up, self.down = (Linear(g(k + ".weight"), g(k + ".bias")) for k in ("intermediate.dense", "output.dense"))
        for n, k in (("n1", "attention.output.LayerNorm"), ("n2", "output.LayerNorm")):
            self.register_buffer(n + "w", g(k + ".weight")); self.register_buffer(n + "b", g(k + ".bias"))

    def forward(self, x, rel, idx, mask):
        B, N, _ = x.shape
        split = lambda t: t.view(*t.shape[:-1], HEADS, DIM // HEADS).transpose(-3, -2)
        q, k, v = split(self.attn_query(x)), split(self.attn_key(x)), split(self.attn_value(x))
        pq, pk = split(self.attn_query(rel)), split(self.attn_key(rel))
        ix = idx.expand(B, HEADS, N, N)
        s = q @ k.transpose(-1, -2)
        s = s + (q @ pk.transpose(-1, -2)).gather(-1, ix)
        s = s + (k @ pq.transpose(-1, -2)).gather(-1, ix.transpose(-1, -2)).transpose(-1, -2)
        s = (s / math.sqrt(DIM // HEADS * 3)).masked_fill(~mask[:, None, None, :], torch.finfo(x.dtype).min)
        h = (s.softmax(-1) @ v).transpose(1, 2).reshape(B, N, DIM)
        x = Fn.layer_norm(x + self.attn_out(h), (DIM,), self.n1w, self.n1b, 1e-7)
        return Fn.layer_norm(x + self.down(Fn.gelu(self.up(x))), (DIM,), self.n2w, self.n2b, 1e-7)


class Judge(nn.Module):
    def __init__(self, weights):
        super().__init__()
        w = load_file(str(weights))
        for n, k in (("emb", "embeddings.word_embeddings.weight"), ("e_w", "embeddings.LayerNorm.weight"), ("e_b", "embeddings.LayerNorm.bias")):
            self.register_buffer(n, w["deberta." + k])
        rel = Fn.layer_norm(w["deberta.encoder.rel_embeddings.weight"], (DIM,), w["deberta.encoder.LayerNorm.weight"], w["deberta.encoder.LayerNorm.bias"], 1e-7)
        self.register_buffer("rel", rel)
        self.layers = nn.ModuleList(Layer(w, i) for i in range(LAYERS))
        self.pool = Linear(w["pooler.dense.weight"], w["pooler.dense.bias"])
        self.head_w, self.head_b = nn.Parameter(w["classifier.weight"]), nn.Parameter(w["classifier.bias"])
        self.rank = self.alpha = None

    def lora_layers(self):
        for i, l in enumerate(self.layers):
            for t in TARGETS: yield f"lora.{i}.{t}", getattr(l, t.replace(".", "_"))

    def new_lora(self, rank=8, alpha=16, seed=0):
        g = torch.Generator().manual_seed(seed); self.rank, self.alpha = rank, alpha
        for _, m in self.lora_layers():
            m.add_lora((torch.randn(DIM, rank, generator=g) / rank).to(m.w.device), torch.zeros(rank, DIM, device=m.w.device), alpha / rank)

    def load_package(self, path):
        with open(path, "rb") as f: meta = json.loads(f.read(struct.unpack("<Q", f.read(8))[0]))["__metadata__"]
        t = load_file(str(path)); dev = self.emb.device
        self.rank, self.alpha = int(meta["rank"]), float(meta["alpha"])
        for n, m in self.lora_layers():
            if n + ".A" in t: m.add_lora(t[n + ".A"].to(dev), t[n + ".B"].to(dev), self.alpha / self.rank)
        self.head_w, self.head_b = nn.Parameter(t["head.weight"].T.contiguous().to(dev)), nn.Parameter(t["head.bias"].to(dev))

    def save_package(self, path, intent):
        cpu = lambda x: x.detach().float().cpu().contiguous()
        t = {"head.weight": cpu(self.head_w.T), "head.bias": cpu(self.head_b)}
        for n, m in self.lora_layers(): t[n + ".A"], t[n + ".B"] = cpu(m.A), cpu(m.B)
        save_file(t, str(path), {"abi": "lora-v2", "format_version": "2", "class": "judgment", "intent": intent, "rank": str(self.rank), "alpha": str(float(self.alpha)),
                                 "target_modules": json.dumps(sorted(TARGETS)), "max_tokens": str(MAX_TOKENS), "foundation_hash": FOUNDATION_HASH,
                                 "foundation_version": "minicheck-deberta-v3-large", "tokenizer_hash": TOKENIZER_HASH})

    def forward(self, seqs):
        n, dev = max(map(len, seqs)), self.emb.device
        ids = torch.tensor([s + [0] * (n - len(s)) for s in seqs], device=dev)
        mask = torch.tensor([[1] * len(s) + [0] * (n - len(s)) for s in seqs], device=dev).bool()
        x = Fn.layer_norm(self.emb[ids], (DIM,), self.e_w, self.e_b, 1e-7) * mask[..., None]
        idx = buckets(n, dev)
        for l in self.layers:
            x = torch.utils.checkpoint.checkpoint(l, x, self.rel, idx, mask, use_reentrant=False) if self.training and getattr(self, "ckpt", False) else l(x, self.rel, idx, mask)
        z = Fn.linear(Fn.gelu(self.pool(x[:, 0])), self.head_w, self.head_b)
        return z[:, 1] - z[:, 0]
