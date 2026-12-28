"""python3 -m real.swap OUT.jsonl data/frozen/test_real.jsonl   Do our scores follow the reference, or do they just like some answers?

Keep each pair of answers, but take the question and the reference from another case. Now both answers are wrong,
so a judge without a taste for one writing style should be near 50%.
"""
import json, random, sys
from pathlib import Path

if __name__ == "__main__":
    q = random.Random(1).sample([json.loads(l) for l in Path(sys.argv[2]).read_text().splitlines()], 150); out = []
    for i, r in enumerate(q):
        o = q[(i + 37) % 150]; r = {**r, "truth": o["truth"], "prompt": o["prompt"], "error": "-"}; r.pop("unsure"); out.append(r)
    Path(sys.argv[1]).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out))
