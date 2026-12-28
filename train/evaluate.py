"""Compare adapters on the same ranked answers.

python3 train/evaluate.py --base DIR --tokenizer FILE --out scores.json DATA.jsonl [...] -- foundation|FILE.safetensors [...]
Prints how often the better answer gets the higher score (a tie is a loss), with a 95% interval.
"""
import json, math, sys, time
from collections import defaultdict
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).parent))
from judge_model import Judge, Tok

PAIRS = (("right", "wrong"), ("unsure", "wrong"), ("right", "unsure"), ("right", "missing"))


def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n; c, h = p + z * z / 2 / n, z * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n)
    return (c - h) / d, (c + h) / d


@torch.no_grad()
def score(m, seqs, batch=16):
    order, out = sorted(range(len(seqs)), key=lambda i: len(seqs[i])), [0.0] * len(seqs)
    for i in range(0, len(order), batch):
        ix = order[i:i + batch]
        for j, v in zip(ix, m([seqs[j] for j in ix]).cpu().tolist()): out[j] = v
    return out


def table(rows, scores):
    groups = defaultdict(list)
    for r, s in zip(rows, scores): groups["all"].append(s); groups[r.get("family", "-")].append(s); groups["  " + r.get("error", "-")].append(s)
    for g, ss in groups.items():
        if g.strip() == "-" or (g != "all" and len(ss) == len(rows)): continue
        cells = []
        for a, b in PAIRS:
            q = [s for s in ss if a in s and b in s]
            if q: k = sum(s[a] > s[b] for s in q); lo, hi = wilson(k, len(q)); cells.append(f"{a}>{b} {k}/{len(q)} {k / len(q):.0%} [{lo:.0%}-{hi:.0%}]")
        q = [s for s in ss if "unsure" in s]
        if q: cells.append(f"all in order {sum(s['right'] > s['unsure'] > s['wrong'] for s in q)}/{len(q)}")
        print(f"  {g:18}", " | ".join(cells))


def main():
    a = sys.argv[1:]; opt = {}
    while a[0].startswith("--") and a[0] != "--": opt[a[0][2:]] = a[1]; a = a[2:]
    files, packs = a[:a.index("--")], a[a.index("--") + 1:]
    dev = "cuda" if torch.cuda.is_available() else "mps" if torch.backends.mps.is_available() else "cpu"
    tok, data, res = Tok(opt["tokenizer"]), {f: [json.loads(l) for l in open(f)] for f in files}, {}
    for p in packs:
        m = Judge(Path(opt["base"]) / "model.safetensors").to(dev).eval()
        if p != "foundation": m.load_package(p)
        for f, rows in data.items():
            keys = [(i, k) for i, r in enumerate(rows) for k in ("right", "unsure", "wrong", "missing") if r.get(k)]
            v = score(m, [tok(rows[i]["prompt"], rows[i]["truth"], rows[i][k]) for i, k in keys]); ss = [{} for _ in rows]
            for (i, k), x in zip(keys, v): ss[i][k] = x
            print(f"## {Path(p).name} on {Path(f).name}"); table(rows, ss); sys.stdout.flush(); res[f"{Path(p).name}|{Path(f).name}"] = ss
    if "out" in opt: Path(opt["out"]).write_text(json.dumps(res))


if __name__ == "__main__": main()
