"""python3 -m real.pairs OUT.jsonl real_*.jsonl   Turn collected answers into ranked cases.

wrong is always what a model really said. right is another model's real answer to the same document when one exists,
otherwise it is written from the known values. unsure is written from the document.
"""
import json, random, sys
from collections import defaultdict
from datetime import date
from pathlib import Path

from pairgen import ja_documents as J
from .collect import DOUBT, grade, summary


def main():
    out, rng, by = Path(sys.argv[1]), random.Random("real-pairs/v1"), defaultdict(list)
    for f in sys.argv[2:]:
        rs = [json.loads(l) for l in Path(f).read_text().splitlines()]
        for r in rs: r["grade"], r["doubt"] = grade(r, r["answer"]), bool(DOUBT.search(r["answer"])); by[r["prompt"]].append(r)
        summary(rs)
    rows = []
    for rs in by.values():
        ok = [r for r in rs if r["grade"] == "right"]
        for r in rs:
            if r["grade"] != "wrong" or r["doubt"]: continue
            x, y, d = r["x"], r["y"], date.fromisoformat(r["dv"]); a = J.f_yen(rng, r["av"]); q = lambda t: rng.choice(J.UNSURE["ood"]).format(t=t)
            pick = rng.choice(ok) if ok else None
            rows.append({"family": r["model"], "prompt": r["prompt"], "truth": r["truth"], "error": "right answer is real" if pick else "right answer is written",
                         "right": pick["answer"] if pick else J.say(rng, x, y, a, J.f_date(rng, d)), "wrong": r["answer"],
                         "unsure": J.say(rng, x, y, q(r["at"]), J.f_date(rng, d)) if rng.random() < .5 else J.say(rng, x, y, a, q(r["dt"]))})
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)); print(len(rows), "cases,", sum("is real" in r["error"] for r in rows), "with a real right answer")


if __name__ == "__main__": main()
