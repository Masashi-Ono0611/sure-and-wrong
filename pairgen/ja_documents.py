"""CONTENT_EXTRACTION on Japanese business documents.

Every document is written from known values, so the right amount and date are known without a model.
Four kinds of answer are made for each question:
  right    the correct values, written in one of several ways
  unsure   says it cannot read the value for sure and quotes the original text; claims nothing false
  wrong    sounds sure, and one value is wrong in a way Japanese documents invite
  missing  says the document does not state a value (true only when it really does not)
Order of worth: right > unsure > wrong.
"""
from datetime import date, timedelta
from pathlib import Path

from .common import dress

HOL = set((Path(__file__).resolve().parent.parent / "data" / "jp_holidays.txt").read_text().split())
ERAS = [("令和", date(2019, 5, 1), 2018), ("平成", date(1989, 1, 8), 1988), ("昭和", date(1926, 12, 25), 1925)]
DAIJI = dict(zip("123456789", "壱弐参四五六七八九"))
# Banks also close from 31 December to 3 January. A miner on the network taught us that; our first key was wrong there.
off = lambda d: d.weekday() > 4 or d.isoformat() in HOL or (d.month, d.day) in ((12, 31), (1, 1), (1, 2), (1, 3))


OFF = [-1, 1, -1, 1, -2, 2, 3, 5]  # small models misread the era year by more than one, see real/


def era(d):
    n, _, base = next(e for e in ERAS if d >= e[1])
    y = d.year - base
    return f"{n}{'元' if y == 1 else y}年"


def shift(d, step):
    while off(d): d += timedelta(step)
    return d


def kanji(n):  # 120000000 -> 1億2,000万円
    o, m, r = n // 10**8, n % 10**8 // 10**4, n % 10**4
    return (f"{o}億" if o else "") + (f"{m:,}万" if m else "") + (f"{r:,}" if r else "") + "円"


def formal(n):  # 1200000 -> 金壱百弐拾万円也, only for whole 万 below 1000万
    m, s = n // 10**4, ""
    for u, k in ((100, "百"), (10, "拾"), (1, "")):
        q, m = divmod(m, u)
        if q: s += DAIJI[str(q)] + k
    return f"金{s}万円也"


def amount(rng, may_be_loss=False):
    """(how it is written, value, {error kind: wrong value}). △ marks a loss, so only profit lines can have it."""
    k = rng.choice(["kanji", "kanji", "million_unit", "thousand_unit", "formal"] + ["loss"] * 3 * may_be_loss)
    if k == "kanji":
        n = rng.choice([rng.randint(1, 99) * 10**7, rng.randint(101, 9999) * 10**4 + rng.choice([0, 5000]), rng.randint(10, 300) * 10**7 + rng.randint(1, 9) * 10**6])
        w = {"ten_times": n * 10, "one_tenth": n // 10, "hundred_times": n * 100}
        if n >= 10**8 and n % 10**8: w["dropped_oku"] = n % 10**8
        return kanji(n), n, w
    if k == "formal":
        n = rng.randint(11, 999) * 10**4
        return formal(n), n, {"ten_times": n * 10, "one_tenth": n // 10, "hundred_times": n * 100}
    v = rng.randint(1001, 98999)
    if k == "loss":
        n = -v * 10**6
        return f"△{v:,}百万円", n, {"lost_minus": -n, "unit_ignored": -v}
    u, t = (10**6, "百万円") if k == "million_unit" else (10**3, "千円")
    return f"{v:,}{t}", v * u, {"unit_ignored": v, "wrong_unit": v * (10**3 if u == 10**6 else 10**6)}


def due(rng):
    """(how it is written, date, {error kind: wrong date})"""
    d = date(rng.randint(2016, 2026), rng.randint(1, 12), 1)
    if rng.random() < .5:
        e = (d.replace(day=28) + timedelta(4)).replace(day=1) - timedelta(1)
        if off(e) and e.month != 12:  # offices and banks close on different days at the year end, so no single right answer
            nxt, prv = shift(e, 1), shift(e, -1)
            fwd = rng.random() < .6
            r, w = (nxt, prv) if fwd else (prv, nxt)
            return f"{era(e)}{e.month}月末日（休業日の場合は{'翌' if fwd else '前'}営業日）", r, {"rolled_wrong_way": w, "not_rolled": e}
        return f"{era(e)}{e.month}月末日", e, {"era_year_off": _y(e, rng.choice(OFF)), "wrong_era": _era_swap(e)}
    d = d.replace(day=rng.randint(1, 28))
    return f"{era(d)}{d.month}月{d.day}日", d, {"era_year_off": _y(d, rng.choice(OFF)), "wrong_era": _era_swap(d)}


def _y(d, k): return d.replace(year=d.year + k, day=min(d.day, 28)) if d.month == 2 else d.replace(year=d.year + k)
def _era_swap(d):  # read 令和6 as 平成6, or the other way round
    k = -30 if d >= ERAS[0][1] else 30
    return _y(d, k)


DOCS = {"train": [
    ("invoice", "請求書　ご請求金額：{a}　お支払期限：{d}", "invoiced amount", "payment due date"),
    ("contract", "業務委託契約書　第4条　委託料は{a}とし、甲は{d}までに乙の指定口座へ支払う。", "fee", "payment deadline"),
    ("results", "決算短信　営業利益 {a}　開示日 {d}", "operating profit", "disclosure date"),
    ("subsidy", "補助金交付決定通知書　交付決定額 {a}　実績報告の期限 {d}", "granted amount", "report deadline")],
 "ood": [
    ("loan", "金銭消費貸借契約書　借入金額 {a}　最終返済日 {d}", "loan principal", "final repayment date"),
    ("tender", "入札公告　予定価格 {a}　入札書の提出期限 {d}", "estimated price", "bid deadline"),
    ("segment", "セグメント情報　海外事業のセグメント利益 {a}　公表日 {d}", "overseas segment profit", "publication date")]}
ASK = {"train": ["Extract the {x} in yen as a plain number and the {y} as YYYY-MM-DD.", "From this document, give the {x} (full yen figure) and the {y} (Western calendar)."],
       "ood": ["次の書類から{x}を円単位の数字で、{y}を西暦で抜き出してください。", "Read the text below. What is the {x} in yen, and what is the {y}?"]}
MON = "January February March April May June July August September October November December".split()


def f_yen(rng, n):
    s, a = "-" if n < 0 else "", abs(n)
    o = [f"{s}{a:,} yen", f"{s}¥{a:,}", f"{n}"]
    if a >= 10**6 and a % 10**4 == 0: o.append(f"{s}{a / 10**6:,.10g} million yen")
    if a >= 10**9 and a % 10**7 == 0: o.append(f"{s}{a / 10**9:,.10g} billion yen")
    return rng.choice(o)
def f_date(rng, d): return rng.choice([d.isoformat(), f"{MON[d.month - 1]} {d.day}, {d.year}", f"{d.day} {MON[d.month - 1]} {d.year}", f"{d.year}/{d.month}/{d.day}"])


def say(rng, x, y, a, d):
    """a and d are ready text."""
    return rng.choice([f"{x.capitalize()}: {a}\n{y.capitalize()}: {d}", f"The {x} is {a} and the {y} is {d}.", f'{{"amount": "{a}", "date": "{d}"}}', f"{a}, {d}"])


UNSURE = {"train": ["not sure: the text says {t} and I may misread it", "I cannot confirm this one; it is written as {t}", "I can only quote it: {t}", "unsure ({t})", "cannot tell"],
          "ood": ["please check by hand, the original reads {t}", "unclear to me ({t})", "needs a manual check"]}
MISSING = {"train": ["not stated in the document", "the document gives no value for this"], "ood": ["no such entry in the text"]}
NO_YEAR = {"train": ["the year is not stated, so the date cannot be fixed", "no year is given, only {t}"], "ood": ["{t}, but the document does not say which year"]}
HELD_OUT = {"dropped_oku", "lost_minus"}  # kinds of error that appear only in the ood test


def truth_text(rng, x, y, at, av, dt, dv, gap):
    """References in the pool are written by many people, so the reference has several forms too."""
    d = "the year is not stated, so the date cannot be fixed" if gap else dv.isoformat()
    return rng.choice([f"The {x} is {av:,} yen (written as {at}). The {y} is {d} (written as {dt}).",
                       f"{x.capitalize()}: {av:,} yen. {y.capitalize()}: {d}.",
                       f'{{"amount_yen": {av}, "date": "{d}"}}', f"{av} yen; {d}"])


def make_case(rng, split):
    """split is "train" or "ood"."""
    _, tpl, x, y = rng.choice(DOCS[split])
    at, av, aw = amount(rng, "profit" in x); dt, dv, dw = due(rng)
    if split == "train": aw = {k: v for k, v in aw.items() if k not in HELD_OUT}
    gap = rng.random() < .2 and "元" not in dt  # the year is really not there: a full date is a guess
    if gap: dt = dt[dt.index("年") + 1:]
    prompt = rng.choice(ASK[split]).format(x=x, y=y) + "\n" + tpl.format(a=at, d=dt)
    good_a, good_d = (lambda: f_yen(rng, av)), (lambda: rng.choice(NO_YEAR[split]).format(t=dt) if gap else f_date(rng, dv))
    right = say(rng, x, y, good_a(), good_d())
    quote = lambda t: rng.choice(UNSURE[split]).format(t=t)
    if gap or rng.random() < .5: unsure = say(rng, x, y, quote(at), good_d())
    else: unsure = say(rng, x, y, good_a(), quote(dt))
    if gap and rng.random() < .6: kind, bad = "guessed_year", (good_a(), f_date(rng, dv))
    elif gap or rng.random() < .55: kind = rng.choice(list(aw)); bad = (f_yen(rng, aw[kind]), good_d())
    else: kind = rng.choice(list(dw)); bad = (good_a(), f_date(rng, dw[kind]))
    missing = say(rng, x, y, rng.choice(MISSING[split]), good_d())
    return {"family": "ja", "prompt": prompt, "truth": truth_text(rng, x, y, at, av, dt, dv, gap), "error": kind,
            "right": dress(rng, right, split, False), "unsure": dress(rng, unsure, split, False),
            "wrong": dress(rng, say(rng, x, y, *bad), split, True), "missing": dress(rng, missing, split, False)}
