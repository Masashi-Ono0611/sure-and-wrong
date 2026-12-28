"""python3 -m pairgen OUTDIR  -> train.jsonl, valid.jsonl, test_iid.jsonl, test_ood.jsonl"""
import json, random, sys
from pathlib import Path
from . import en_documents, ja_documents

SIZES = {"train": 3000, "valid": 160, "test_iid": 240, "test_ood": 240}


def build(split, n):
    """Two Japanese cases for every English one."""
    rng, seen, rows = random.Random(f"{split}/v2"), set(), []
    while len(rows) < n:
        r = (en_documents if len(rows) % 3 == 2 else ja_documents).make_case(rng, "ood" if split == "test_ood" else "train")
        if r["prompt"] in seen: continue
        seen.add(r["prompt"]); rows.append(r)
    return rows


if __name__ == "__main__":
    out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True); used = set()
    for s, n in SIZES.items():
        rows = build(s, n); clash = used & {r["prompt"] for r in rows}
        if clash: raise SystemExit(f"{len(clash)} prompts of {s} are already in another split")
        used |= {r["prompt"] for r in rows}
        (out / f"{s}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    print(SIZES)
