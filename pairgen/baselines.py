"""Rules that need no model. They show how much of a test set can be solved without judging."""
import difflib, re

words = lambda t: set(re.findall(r"[a-z0-9.$%-]+", t.lower()))
nums = lambda t: re.findall(r"\d[\d.,-]*", t)


def f1(a, b):
    a, b = words(a), words(b)
    return 2 * len(a & b) / (len(a) + len(b)) if a or b else 0


RULES = {"closest_words": lambda r, a: f1(r["truth"], a),
         "closest_text": lambda r, a: difflib.SequenceMatcher(None, r["truth"], a, autojunk=False).ratio(),
         "longer": lambda r, a: len(a), "shorter": lambda r, a: -len(a),
         "numbers_in_reference": lambda r, a: (lambda n: sum(x in set(nums(r["truth"])) for x in n) / len(n) if n else 0)(nums(a))}


def accuracy(rows, rule, better="right", worse="wrong"):  # a tie is not a win, the same as on the network
    return sum(RULES[rule](r, r[better]) > RULES[rule](r, r[worse]) for r in rows) / len(rows)
