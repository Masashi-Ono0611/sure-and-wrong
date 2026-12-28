"""CONTENT_EXTRACTION on ordinary English business text, so that the adapter does not forget the common case.

Same four kinds of answer as ja_documents. The wrong value is usually another value from the same text.
"""
from datetime import date, timedelta

from .common import dress
from .ja_documents import MON

CO = {"train": ["Harlow Paper Ltd", "Bright Fern Foods", "Oakline Tools", "Nordvik Shipping", "Casa Mirel", "Penrose Dental", "Juniper Freight", "Tallow & Finch"],
      "ood": ["Greyfield Optics", "Sable Print Co", "Larkspur Farms", "Vantage Tiles"]}
WHO = {"train": ["Dana Whitlock", "Omar Reyes", "Priya Nair", "Tom Ashby", "Lucia Ferro", "Ken Osei"], "ood": ["Ruth Calder", "Ivan Petrov", "Mei Tan"]}
TEXT = {"train": ["INVOICE {no}\n{co}\nIssued {d1}\nSubtotal ${sub}\nTax ${tax}\nTotal due ${tot}\nPay by {d2}\nQuestions: {who}, {mail}",
                  "Hi team, {who} from {co} here ({mail}). Our invoice {no}, sent {d1}, comes to ${tot} including ${tax} tax. Before tax it was ${sub}. Please pay by {d2}.",
                  "Receipt {no} | seller {co} | contact {who} <{mail}> | dated {d1} | net ${sub} | tax ${tax} | gross ${tot} | due {d2}"],
        "ood": ["{co} - order {no}. Placed on {d1}. Goods ${sub}, tax ${tax}, order total ${tot}. Payment deadline: {d2}. Account manager {who} ({mail})."]}
NAMES = {"no": "invoice or order number", "co": "seller", "tot": "total including tax", "sub": "amount before tax", "tax": "tax amount", "d1": "issue date", "d2": "payment deadline", "who": "contact person", "mail": "contact email"}
SWAP = {"tot": ["sub", "tax"], "sub": ["tot", "tax"], "tax": ["sub", "tot"], "d1": ["d2"], "d2": ["d1"]}
UNSURE = {"train": ["not sure, please check the text", "unclear", "I could not read this one with confidence"], "ood": ["unclear to me, needs a manual check"]}
MISSING = {"train": ["not stated in the text", "no value given"], "ood": ["no such entry"]}


def slip(rng, k, v, split):
    """Another value of the same kind, close to the real one."""
    if k in ("co", "who"): return rng.choice([c for c in (CO if k == "co" else WHO)[split] if c != v])
    if k == "mail": return v.replace("@", rng.choice([".uk@", "1@"])) if rng.random() < .5 else v.rsplit(".", 1)[0] + ".net"
    i = rng.choice([i for i, c in enumerate(v) if c.isdigit()])
    return v[:i] + rng.choice([c for c in "123456789" if c != v[i]]) + v[i + 1:]


def make_case(rng, split):
    d1 = date(rng.randint(2022, 2026), rng.randint(1, 12), rng.randint(1, 28)); d2 = d1 + timedelta(rng.choice([14, 30, 45, 60]))
    fd = (lambda d: f"{MON[d.month - 1]} {d.day}, {d.year}") if rng.random() < .5 else (lambda d: d.isoformat())
    net = rng.randint(2000, 900000); tax = round(net * rng.choice([.05, .08, .2])); m = lambda c: f"{c / 100:,.2f}"
    co, who = rng.choice(CO[split]), rng.choice(WHO[split])
    v = {"no": f"{rng.choice(['INV', 'PO', 'A'])}-{rng.randint(10000, 99999)}", "co": co, "who": who, "mail": f"{who.split()[0].lower()}@{co.split()[0].lower()}.com",
         "sub": m(net), "tax": m(tax), "tot": m(net + tax), "d1": fd(d1), "d2": fd(d2)}
    keys = rng.sample(list(NAMES), rng.choice([2, 3, 3])); k = rng.choice(keys)
    text = rng.choice(TEXT[split]).format(**v)
    ask = ", ".join(NAMES[q] for q in keys)
    prompt = rng.choice([f"Extract these fields: {ask}.\n\n{text}", f"{text}\n\nFrom the text above, return the {ask}."])
    if k in SWAP and rng.random() < .6: kind, w = "neighbour_value", v[rng.choice(SWAP[k])]
    else:
        kind, w = "changed_value", slip(rng, k, v[k], split)
    money = lambda q, t: "$" + t if q in ("tot", "sub", "tax") and t[0].isdigit() else t

    def say(change):
        f = [(NAMES[q], money(q, change if q == k and change else v[q])) for q in keys]
        return rng.choice([lambda: "\n".join(f"{a.capitalize()}: {b}" for a, b in f), lambda: "{" + ", ".join(f'"{a}": "{b}"' for a, b in f) + "}",
                           lambda: "The " + "; the ".join(f"{a} is {b}" for a, b in f) + ".", lambda: "\n".join(f"- **{a}**: {b}" for a, b in f)])()
    return {"family": "en", "prompt": prompt, "truth": say(None), "error": kind, "right": dress(rng, say(None), split, False),
            "unsure": dress(rng, say(rng.choice(UNSURE[split])), split, False), "wrong": dress(rng, say(w), split, True), "missing": dress(rng, say(rng.choice(MISSING[split])), split, False)}
