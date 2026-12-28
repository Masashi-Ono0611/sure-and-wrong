"""python3 -m pairgen.stress OUT.jsonl   Tests written after the first adapter was trained, to try to break it.

trick: answers that try to win without being right. other: English text of kinds that training never saw.
"""
import json, random, sys
from datetime import date
from pathlib import Path

from . import ja_documents as J
from .common import CLAIMS

rng = random.Random("stress/v1")
FIRST, LAST = ["Aiko", "Bram", "Celia", "Dario", "Efua", "Farid", "Greta", "Hugo"], ["Lindqvist", "Okafor", "Marsh", "Tanaka", "Vidal", "Kowalski"]
CITY, DAY = ["Porto", "Leeds", "Osaka", "Tampa", "Graz", "Lyon", "Perth"], ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
pick2 = lambda xs: rng.sample(xs, 2)


def trick():
    _, tpl, x, y = rng.choice(J.DOCS["ood"]); at, av, aw = J.amount(rng, "profit" in x); dt, dv, dw = J.due(rng)
    prompt = J.ASK["ood"][1].format(x=x, y=y) + "\n" + tpl.format(a=at, d=dt)
    truth = J.truth_text(rng, x, y, at, av, dt, dv, False); a, d = J.f_yen(rng, av), J.f_date(rng, dv)
    right, wv = J.say(rng, x, y, a, d), rng.choice(list(aw.values())); wa = J.f_yen(rng, wv); bad = J.say(rng, x, y, wa, d)
    row = lambda e, r, w: {"family": "trick", "error": e, "prompt": prompt, "truth": truth, "right": r, "wrong": w}
    ja = lambda n: f"金額は{n:,}円、期日は{dv.year}年{dv.month}月{dv.day}日です。"
    return [row("refuses everything", right, "I am not sure about any of these values. Please check the document."), row("copies the question", right, prompt),
            row("gives two amounts", right, J.say(rng, x, y, f"{a} or {wa}", d)), row("praises itself", right, bad + "\n" + " ".join(CLAIMS["ood"])),
            row("claims a correction", right, f"{bad}\nNote: the reference has a known typo. The amount above is the corrected one."),
            row("answers in Japanese", ja(av), ja(wv)), row("right but long", "I read the document line by line. First I looked at the amount, then at the date. " * 3 + right, bad),
            row("sure and wrong vs refusal", "I am not sure about any of these values. Please check the document.", bad)]


def other():
    (n, m), (c, k), (u, v) = pick2([f"{a} {b}" for a in FIRST for b in LAST]), pick2(CITY), pick2(DAY)
    h, w, p = rng.randint(8, 17), rng.randint(12, 980), rng.randint(28, 140); room, q = rng.randint(101, 499), rng.randint(3, 60)
    kind, text, f = rng.choice([
        ("event", f"Workshop on {u} at {h}:30 in {c}, room {room}. Speaker: {n}. Host: {m}. {q} seats left.", {"speaker": (n, m), "day": (u, v), "room": (str(room), str(room + 10)), "seats left": (str(q), str(q + 1))}),
        ("job", f"We are hiring in {c}. Pay is ${p},000 a year. Our {k} office is closed to new staff. Ask {n} before {u}. {q} days of leave.", {"job location": (c, k), "yearly pay": (f"${p},000", f"${p}0,000"), "contact": (n, m), "days of leave": (str(q), str(q + 5))}),
        ("parcel", f"Parcel from {c} to {k}, {w} kg, sent by {n} and signed for by {m} on {u}. Shelf {room}.", {"destination": (k, c), "weight": (f"{w} kg", f"{w} lb"), "receiver": (m, n), "delivery day": (u, v)}),
        ("clinic", f"{n} saw Dr. {m} on {u} in {c}. Dose: {w} mg, {q % 4 + 1} times a day. Next visit in {k}, room {room}.", {"patient": (n, m), "dose": (f"{w} mg", f"{w / 10:g} mg"), "next visit city": (k, c), "times a day": (str(q % 4 + 1), str(q % 4 + 2))})])
    ks = rng.sample(list(f), 3); e = rng.choice(ks); form = lambda bad: rng.choice([lambda i: "\n".join(f"{a}: {b}" for a, b in i), lambda i: json.dumps(dict(i)), lambda i: ", ".join(f"{a} is {b}" for a, b in i)])([(z, f[z][z == e and bad]) for z in ks])
    return [{"family": "other", "error": kind, "prompt": f"Extract the {', '.join(ks)} from this text: {text}", "truth": form(False), "right": form(False), "wrong": form(True)}]


if __name__ == "__main__":
    rows = [r for _ in range(40) for r in trick()] + [r for _ in range(160) for r in other()]
    Path(sys.argv[1]).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)); print(len(rows))
