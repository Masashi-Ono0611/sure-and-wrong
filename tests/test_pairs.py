import random, re, unicodedata, unittest
from datetime import date, timedelta
from pairgen import ja_documents as J
from pairgen.__main__ import build


def read_yen(t):
    """A second reader of Japanese amounts, written apart from the generator, to check its labels."""
    n = 0
    if t.startswith("金"):
        d = {c: i for i, c in enumerate("零壱弐参四五六七八九")}; cur = 0
        for c in t[1:t.index("万")]:
            if c in d: cur = d[c]
            else: n += cur * {"拾": 10, "百": 100}[c]; cur = 0
        return (n + cur) * 10**4
    sign, t = (-1, t[1:]) if t[0] == "△" else (1, t)
    for unit, k in (("百万円", 10**6), ("千円", 10**3)):
        if t.endswith(unit): return sign * int(t[:-len(unit)].replace(",", "")) * k
    for num, u in re.findall(r"([\d,]+)([億万]?)", t): n += int(num.replace(",", "")) * {"億": 10**8, "万": 10**4, "": 1}[u]
    return sign * n


def read_date(t):
    e, y, m, d = re.match(r"(令和|平成|昭和)(元|\d+)年(\d+)月(末|\d+)日", t).groups()
    y = {"令和": 2018, "平成": 1988, "昭和": 1925}[e] + (1 if y == "元" else int(y)); m = int(m)
    r = date(y + m // 12, m % 12 + 1, 1) - timedelta(1) if d == "末" else date(y, m, int(d))
    step = 1 if "翌営業日" in t else -1 if "前営業日" in t else 0
    while step and (r.weekday() > 4 or r.isoformat() in J.HOL or f"{r:%m%d}" in ("1231", "0101", "0102", "0103")): r += timedelta(step)
    return r


class Labels(unittest.TestCase):
    def test_second_reader_agrees(self):
        rng = random.Random(1)
        for _ in range(4000):
            t, n, wrong = J.amount(rng, True); self.assertEqual(read_yen(t), n, t); self.assertNotIn(n, wrong.values(), t)
            t, d, wrong = J.due(rng); self.assertEqual(read_date(t), d, t); self.assertNotIn(d, wrong.values(), t)

    def test_second_reader_can_fail(self):  # the check above must be able to go red
        self.assertNotEqual(read_yen("1億2,000万円"), 12_000_000)
        self.assertNotEqual(read_date("令和6年6月末日（休業日の場合は翌営業日）"), date(2024, 6, 28))
        self.assertEqual(read_date("令和6年6月末日（休業日の場合は翌営業日）"), date(2024, 7, 1))
        self.assertEqual(read_date("令和6年6月末日（休業日の場合は前営業日）"), date(2024, 6, 28))

    def test_year_end_is_closed(self):
        self.assertEqual(J.shift(date(2023, 12, 31), 1), date(2024, 1, 4))

    def test_era_years_exist(self):
        rng = random.Random(2)
        for _ in range(4000):
            t, d, _ = J.due(rng)
            if "平成31" in t: self.assertLess(read_date(t), date(2019, 5, 8), t)

    def test_cases(self):
        rows = build("train", 900) + build("test_ood", 300)
        self.assertEqual(rows[:900], build("train", 900))
        for r in rows:
            self.assertLessEqual(len(r["prompt"]), 400); self.assertLessEqual(len(r["truth"]), 700)
            self.assertEqual(len({r[k] for k in ("right", "unsure", "wrong", "missing")}), 4)
        self.assertFalse(J.HELD_OUT & {r["error"] for r in rows[:900]})
        self.assertTrue(J.HELD_OUT <= {r["error"] for r in rows[900:]})


if __name__ == "__main__": unittest.main()
