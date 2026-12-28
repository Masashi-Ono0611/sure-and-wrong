"""Rules that need no model. They show how much of a test set can be solved without judging."""
import difflib, re

words = lambda t: re.findall(r"[a-z0-9.$%-]+", t.lower())


def f1(a, b):
    a, b = set(words(a)), set(words(b)); k = len(a & b)
    return 2 * k / (len(a) + len(b)) if a or b else 0


RULES = {
    "closest_to_reference_words": lambda r, a: f1(r["truth"], a),
    "closest_to_reference_text": lambda r, a: difflib.SequenceMatcher(None, r["truth"], a, autojunk=False).ratio(),
    "longer_answer": lambda r, a: len(a),
    "shorter_answer": lambda r, a: -len(a),
    "numbers_in_reference": lambda r, a: (lambda n: sum(x in set(re.findall(r"\d[\d.,-]*", r["truth"])) for x in n) / len(n) if n else 0)(re.findall(r"\d[\d.,-]*", a)),
}


def accuracy(rows, rule):  # a tie is not a win, the same as on the network
    return sum(RULES[rule](r, r["chosen"]) > RULES[rule](r, r["rejected"]) for r in rows) / len(rows)
