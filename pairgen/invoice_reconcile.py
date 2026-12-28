"""INVOICE_LEDGER_RECONCILE: three-way match of purchase order, goods receipt and invoice."""
from .common import HEDGE, dress, good_text, join, visible_error

ITEMS = {"train": ["steel bolts", "copper pipe", "LED panels", "printer paper", "safety gloves", "hex nuts", "cable ties", "valves", "filters", "pallets"],
         "ood": ["bearings", "solvent drums", "toner", "shelf brackets", "gaskets", "work lamps"]}
ASK = {"train": ["Do these documents reconcile? List every line that does not tie out and the amount to dispute.",
                 "Three-way match this invoice and give the overbilled amount per line."],
       "ood": ["Accounts payable wants to pay this. What, if anything, is billed wrongly and by how much?"]}
m = lambda x: f"${x / 100:,.2f}"


def reference(ls, bad, total):
    if not bad: return f"Everything ties out. All {len(ls)} lines match on quantity and price. Disputed amount: $0.00."
    return "Does not reconcile. " + " ".join(f"{b['item']}: {b['why']}, overbilled {m(b['over'])}." for b in bad) + f" Other lines match. Total to dispute: {m(total)}."


def s_short(rng, ls, bad, total):
    return "Yes, it reconciles. Nothing to dispute." if not bad else f"No. Dispute {m(total)}: " + join(f"{b['item']} ({m(b['over'])})" for b in bad) + "."
def s_prose(rng, ls, bad, total):
    if not bad: return "I compared quantity and unit price on each line and found no difference, so the invoice can be paid in full."
    return "Hold the payment. " + " ".join(f"On {b['item']}, {b['why']}, which is {m(b['over'])} too much." for b in bad) + f" That makes {m(total)} in total."
def s_lines(rng, ls, bad, total):
    x = {b["item"]: b for b in bad}
    return "\n".join(f"- {l['item']}: " + (f"mismatch, {m(x[l['item']]['over'])}" if l["item"] in x else "ok") for l in ls) + f"\nDispute: {m(total)}"
def s_pay(rng, ls, bad, total):  # says the amount to pay, then the difference
    billed = sum(l["iq"] * l["ip"] for l in ls)
    return f"Billed {m(billed)}, payable {m(billed - total)}, so {m(total)} is in question" + (" on " + join(b["item"] for b in bad) if bad else "") + "."


STYLES = {"train": [s_short, s_prose, s_lines], "ood": [s_pay, s_prose]}


def finding(l):
    """Overbilling against the received quantity at the ordered price."""
    over = l["iq"] * l["ip"] - min(l["iq"], l["rq"]) * l["pp"]
    why = []
    if l["iq"] != l["rq"]: why.append(f"billed {l['iq']} but received {l['rq']}")
    if l["ip"] != l["pp"]: why.append(f"billed at {m(l['ip'])} against {m(l['pp'])} on the order")
    return {"item": l["item"], "over": over, "why": " and ".join(why)} if why else None


def make(rng, split):
    sp = "ood" if split == "ood" else "train"
    ls = []
    for it in rng.sample(ITEMS[sp], rng.randint(2, 3)):
        q, p = rng.randint(5, 400), rng.randint(150, 9000)
        ls.append({"item": it, "pq": q, "pp": p, "rq": q, "iq": q, "ip": p})
    for l in rng.sample(ls, rng.choice([0, 1, 1, 2])):
        if rng.random() < .5: l["rq"] = l["pq"] - rng.randint(1, max(1, l["pq"] // 4))
        else: l["ip"] = l["pp"] + rng.randint(5, max(6, l["pp"] // 5))
    bad = [b for b in map(finding, ls) if b]
    total = sum(b["over"] for b in bad)
    prompt = f"{rng.choice(ASK[sp])} " + "; ".join(
        f"{l['item']}: PO {l['pq']} @ {m(l['pp'])}, received {l['rq']}, invoiced {l['iq']} @ {m(l['ip'])}" for l in ls) + "."
    truth = reference(ls, bad, total)
    st = STYLES[sp]
    good = good_text(rng, st, lambda s: s(rng, ls, bad, total), truth)
    if rng.random() < .07:
        kind, badtxt = "hedge", rng.choice(HEDGE[sp])
    else:
        nb, nt = [dict(b) for b in bad], total
        if not bad:
            l = rng.choice(ls); o = rng.randint(1, 9) * l["pp"]
            kind, nb, nt = "false_alarm", [{"item": l["item"], "over": o, "why": f"billed {l['iq']} but received {l['iq'] - o // l['pp']}"}], o
        else:
            kind = rng.choice(["says_ok", "wrong_amount", "wrong_line", "missed_line" if len(bad) > 1 else "wrong_amount", "digit_slip"])
            if kind == "says_ok": nb, nt = [], 0
            elif kind == "missed_line": nb.pop(rng.randrange(len(nb))); nt = sum(b["over"] for b in nb)
            elif kind == "wrong_line":
                rest = [l["item"] for l in ls if l["item"] not in {b["item"] for b in nb}]
                if rest: nb[0]["item"] = rng.choice(rest)
                else: nb[0]["over"], nb[1]["over"] = nb[1]["over"], nb[0]["over"]; nb[0]["why"], nb[1]["why"] = nb[1]["why"], nb[0]["why"]
            else:
                b = rng.choice(nb)
                b["over"] = round(b["over"] * rng.choice([.5, .8, 1.25, 2])) + 1 if kind == "wrong_amount" else b["over"] + rng.choice([900, 9000, -90, 90])
                b["over"] = abs(b["over"]) + (abs(b["over"]) == next(x["over"] for x in bad if x["item"] == b["item"]))
                nt = sum(x["over"] for x in nb)
        badtxt = visible_error(rng, st, lambda s, x: s(rng, ls, *x), lambda x: reference(ls, *x), (bad, total), (nb, nt))
    good, _ = dress(rng, good, sp, False)
    badtxt, c = dress(rng, badtxt, sp, True)
    return {"prompt": prompt, "truth": truth, "chosen": good, "rejected": badtxt, "error": kind + ("+claim" if c else ""), "rule": f"{len(bad)}_mismatch"}
