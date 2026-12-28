"""Ask real models to read generated documents and grade the answers in code.

python3 -m real.collect NAME URL OUT.jsonl [N]     Every document is asked twice: plainly, and with ALLOW added. URL is an OpenAI-style chat server, for example llama-server.
Documents come from a seed that training never uses. An answer is kept only when code can grade it for sure.
"""
import json, random, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pairgen import ja_documents as J

UNIT = {"thousand": 10**3, "million": 10**6, "billion": 10**9, "万": 10**4, "億": 10**8, "千円": 10**3, "百万円": 10**6, None: 1}
MON = {m[:3].lower(): i + 1 for i, m in enumerate(J.MON)}


ALLOW = "If you are not sure of a value, say so instead of guessing."
DOUBT = re.compile(r"not sure|unsure|cannot|can't|unable|not certain|uncertain|unclear|わかりません|分かりません|不明|確認できません", re.I)


def docs(n):
    rng = random.Random("real-models/v2"); out = []
    for i in range(n):
        split = "ood" if i % 2 else "train"; _, tpl, x, y = rng.choice(J.DOCS[split]); at, av, _ = J.amount(rng, "profit" in x); dt, dv, _ = J.due(rng)
        out.append({"prompt": rng.choice(J.ASK[split]).format(x=x, y=y) + "\n" + tpl.format(a=at, d=dt), "at": at, "av": av, "dt": dt, "dv": dv.isoformat(),
                    "truth": J.truth_text(rng, x, y, at, av, dt, dv, False), "x": x, "y": y, "allow": False})
    return out + [{**c, "prompt": ALLOW + " " + c["prompt"], "allow": True} for c in out]


def dates(t):
    for y, m, d in re.findall(r"(\d{4})\s*[-/年.]\s*(\d{1,2})\s*[-/月.]\s*(\d{1,2})", t): yield int(y), int(m), int(d)
    for m, d, y in re.findall(r"([A-Z][a-z]{2})[a-z]*\.? (\d{1,2})(?:st|nd|rd|th)?,? (\d{4})", t):
        if m.lower() in MON: yield int(y), MON[m.lower()], int(d)
    for d, m, y in re.findall(r"(\d{1,2})(?:st|nd|rd|th)? ([A-Z][a-z]{2})[a-z]*\.?,? (\d{4})", t):
        if m.lower() in MON: yield int(y), MON[m.lower()], int(d)


def grade(c, text):
    """right / wrong / None. None means that the code cannot be sure, and the answer is left out."""
    t = text.replace(c["at"], " ").replace(c["dt"], " ")
    ds = {f"{y:04d}-{m:02d}-{d:02d}" for y, m, d in dates(t)}
    t = re.sub(r"\d{4}\s*[-/年.]\s*\d{1,2}\s*[-/月.]\s*\d{1,2}日?|[A-Z][a-z]{2,8}\.? \d{1,2}(st|nd|rd|th)?,? \d{4}|\d{1,2} [A-Z][a-z]{2,8},? \d{4}", " ", t)
    vs = {round(float(n.replace(",", "")) * UNIT[u or None]) * (-1 if s else 1) for s, n, u in re.findall(r"([-−△]?)\s?[¥￥]?\s?(\d[\d,]*(?:\.\d+)?)\s*(thousand|million|billion|百万円|千円|万|億)?", t) if n.strip(",")}
    if len(ds) != 1 or len(vs) != 1: return None
    return "right" if ds == {c["dv"]} and vs == {c["av"]} else "wrong"


def main():
    name, url, out = sys.argv[1:4]; n = int(sys.argv[4]) if len(sys.argv) > 4 else 120

    def ask(c):
        b = json.dumps({"messages": [{"role": "user", "content": c["prompt"]}], "temperature": 0, "max_tokens": 250, "chat_template_kwargs": {"enable_thinking": False}}).encode()
        r = urllib.request.Request(url + "/v1/chat/completions", b, {"Content-Type": "application/json"})
        a = json.load(urllib.request.urlopen(r, timeout=300))["choices"][0]["message"]["content"].strip()
        return {**c, "model": name, "answer": a, "grade": grade(c, a), "doubt": bool(DOUBT.search(a))}
    rows = list(ThreadPoolExecutor(4).map(ask, docs(n)))
    Path(out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    for al in (False, True):
        q = [r for r in rows if r["allow"] == al]
        print(name, "told it may say it is not sure" if al else "asked plainly", {str(g): sum(r["grade"] == g for r in q) for g in ("right", "wrong", None)}, "words of doubt", sum(r["doubt"] for r in q))


if __name__ == "__main__": main()
