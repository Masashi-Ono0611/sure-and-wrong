"""python3 -m real.flip OUT.jsonl real_*.jsonl   Does the adapter read the values, or only the writing style?

Take the same two real answers and change the document, so that the wrong answer becomes the right one.
A judge that reads values must now prefer the other answer. A judge that likes one style will not.
"""
import json, random, re, sys
from collections import defaultdict
from datetime import date
from pathlib import Path

from pairgen import ja_documents as J
from .collect import DOUBT, grade, read


def main():
    rng, by, rows, base = random.Random("flip/v1"), defaultdict(list), [], []
    for f in sys.argv[2:]:
        for r in map(json.loads, Path(f).read_text().splitlines()): by[r["prompt"]].append(r)
    for rs in by.values():
        plain = [r for r in rs if not DOUBT.search(r["answer"]) and not re.search("[万億千百]|令和|平成|Reiwa|Heisei|thousand", r["answer"])]  # no quotes from the old document
        for w in plain:
            ok = [r for r in plain if grade(r, r["answer"]) == "right"]
            if grade(w, w["answer"]) != "wrong" or not ok: continue
            (ds,), (n,) = read(w, w["answer"])
            try: d = date.fromisoformat(ds)
            except ValueError: continue
            if n < 1 or d.year < 1990: continue
            g = rng.choice(ok); at, dt = J.kanji(n), f"{J.era(d)}{d.month}月{d.day}日"
            c = {"family": "same model" if g["model"] == w["model"] else w["model"], "error": "flipped"}
            rows.append({**c, "prompt": w["prompt"].replace(w["at"], at).replace(w["dt"], dt), "truth": J.truth_text(rng, w["x"], w["y"], at, n, dt, d, False), "right": w["answer"], "wrong": g["answer"]})
            base.append({**c, "error": "as asked", "prompt": w["prompt"], "truth": w["truth"], "right": g["answer"], "wrong": w["answer"]})
    Path(sys.argv[1]).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in base + rows)); print(len(rows), "pairs, each asked both ways")


if __name__ == "__main__": main()
