"""Train a lora-v2 adapter on ranked answers.

python3 train/train.py --base DIR --tokenizer FILE --data DIR --out FILE
"""
import argparse, json, math, random, sys, time
from pathlib import Path

import torch
import torch.nn.functional as Fn

sys.path.insert(0, str(Path(__file__).parent))
from judge_model import Judge, Tok

KINDS = ("right", "unsure", "wrong", "missing")
# (better, worse, weight). A confident error is the heaviest mistake: it is the worse side of the two full-weight pairs.
ORDER = (("right", "wrong", 1.0), ("unsure", "wrong", 1.0), ("right", "unsure", .7), ("right", "missing", .5))


def loss_of(s):
    s = dict(zip(KINDS, s.view(-1, len(KINDS)).unbind(1)))
    return sum(w * Fn.softplus(s[b] - s[a]).mean() for a, b, w in ORDER) / sum(w for *_, w in ORDER)


@torch.no_grad()
def check(m, rows, batch=8):
    m.eval(); out = []
    for i in range(0, len(rows), batch): out += m([q for r in rows[i:i + batch] for q in r]).view(-1, len(KINDS)).cpu().tolist()
    m.train(); k = {n: i for i, n in enumerate(KINDS)}
    return {f"{a}>{b}": round(sum(o[k[a]] > o[k[b]] for o in out) / len(out), 3) for a, b, _ in ORDER}


def main():
    p = argparse.ArgumentParser()
    for k in ("base", "tokenizer", "data", "out"): p.add_argument("--" + k, required=True)
    p.add_argument("--intent", default="CONTENT_EXTRACTION"); p.add_argument("--rank", type=int, default=8)
    p.add_argument("--lr", type=float, default=2e-4); p.add_argument("--cases", type=int, default=4); p.add_argument("--accum", type=int, default=2)
    p.add_argument("--epochs", type=float, default=1); p.add_argument("--steps", type=int); p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    if a.cases % a.accum: p.error("--cases must be a multiple of --accum")
    torch.manual_seed(a.seed); rng = random.Random(a.seed)
    dev = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    tok = Tok(a.tokenizer)
    enc = lambda f: [[tok(r["prompt"], r["truth"], r[k]) for k in KINDS] for r in map(json.loads, (Path(a.data) / f).read_text().splitlines())]
    train, valid = enc("train.jsonl"), enc("valid.jsonl")
    m = Judge(Path(a.base) / "model.safetensors"); m.new_lora(a.rank, 2 * a.rank, a.seed); m.to(dev).train()
    ps = [q for q in m.parameters() if q.requires_grad]; opt = torch.optim.AdamW(ps, a.lr, weight_decay=.01)
    micro = a.cases // a.accum; steps = a.steps or int(len(train) * a.epochs / a.cases)
    print(dev, "trained numbers", sum(q.numel() for q in ps), "steps", steps, "before", check(m, valid), flush=True)
    t0, pool, best = time.time(), [], -1
    for s in range(1, steps + 1):
        for g in opt.param_groups: g["lr"] = a.lr * min(1, s / 40) * (.05 + .95 * (1 + math.cos(math.pi * s / steps)) / 2)
        tot = 0
        for _ in range(a.accum):
            if len(pool) < micro: pool = rng.sample(range(len(train)), len(train))
            l = loss_of(m([q for i in [pool.pop() for _ in range(micro)] for q in train[i]])) / a.accum; l.backward(); tot += l.item()
        torch.nn.utils.clip_grad_norm_(ps, 1.0); opt.step(); opt.zero_grad(set_to_none=True)
        if s % 20 == 0: print(f"step {s} loss {tot:.3f} {(time.time() - t0) / s:.2f}s/step", flush=True)
        if s % 150 == 0 or s == steps:
            v = check(m, valid); score = sum(w * v[f"{x}>{y}"] for x, y, w in ORDER); print("valid", s, v, flush=True)
            if score > best: best = score; m.save_package(a.out, a.intent)


if __name__ == "__main__": main()
