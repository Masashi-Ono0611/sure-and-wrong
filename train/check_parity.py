"""Does the PyTorch copy give the same scores as the released ONNX graph?

python3 train/check_parity.py --base DIR --foundation DIR [--package FILE] [--cases 6]
"""
import argparse, json, sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
import torch
from safetensors import safe_open
from safetensors.numpy import load_file

sys.path.insert(0, str(Path(__file__).parent))
from judge_model import Judge, Tok

p = argparse.ArgumentParser()
p.add_argument("--base", required=True); p.add_argument("--foundation", required=True); p.add_argument("--package"); p.add_argument("--cases", type=int, default=6)
a = p.parse_args(); F = Path(a.foundation)
tok = Tok(F / "tokenizer.json"); rows = [json.loads(l) for l in open(Path(__file__).parent.parent / "data/frozen/test_ood.jsonl")][:a.cases]
seqs = [tok(r["prompt"], r["truth"], r[k]) for r in rows for k in ("right", "unsure", "wrong")]
seqs.append(tok(rows[0]["prompt"], rows[0]["truth"], rows[0]["right"] * 60))  # one input that fills all 512 tokens

s = ort.InferenceSession(str(F / "foundation.onnx"), providers=["CPUExecutionProvider"])
w = load_file(a.package or F / "head.safetensors"); meta = safe_open(a.package, "np").metadata() if a.package else {"rank": 16, "alpha": 16}
feed = {}
for i in s.get_inputs():
    if i.name in ("input_ids", "attention_mask"): continue
    v = np.zeros([int(x) for x in i.shape], np.float32)
    if i.name == "lora.scale": v[...] = float(meta["alpha"]) / int(meta["rank"])
    elif i.name in w: v[tuple(slice(0, n) for n in w[i.name].shape)] = w[i.name]
    feed[i.name] = v
onnx = [float(s.run(None, {"input_ids": np.array([q], np.int64), "attention_mask": np.ones((1, len(q)), np.int64), **feed})[0].reshape(-1)[0]) for q in seqs]
m = Judge(Path(a.base) / "model.safetensors").eval()
if a.package: m.load_package(a.package)
with torch.no_grad(): mine = [m([q]).item() for q in seqs]
gap = max(abs(x - y) for x, y in zip(onnx, mine)); print(f"{len(seqs)} inputs, longest {max(map(len, seqs))} tokens, largest difference {gap:.1e}")
sys.exit(gap > 1e-4)
