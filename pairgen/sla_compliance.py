"""SLA_COMPLIANCE: uptime and incident resolution against a stated target."""
from .common import HEDGE, dress, good_text, join, visible_error

ASK = {"train": ["Did the service meet its SLA?", "Check SLA compliance for this period."],
       "ood": ["The customer is asking for credits. Were the service levels kept?"]}
SVC = {"train": ["checkout API", "login service", "search cluster", "file store", "mail relay"], "ood": ["billing gateway", "video transcoder", "map tiles"]}
hm = lambda x: f"{x // 60}h {x % 60:02d}m"


def facts(c):
    tot = c["days"] * 1440
    up = 100 * (tot - c["down"]) / tot
    late = [i for i in c["inc"] if i[1] > c["limit"] * 60]
    return {"up": up, "allowed": tot * (100 - c["target"]) / 100, "up_ok": up >= c["target"], "late": late}


def reference(c, f):
    a = f"Uptime was {f['up']:.3f}% against {c['target']}%, so the uptime target was {'met' if f['up_ok'] else 'missed'} ({c['down']} min down, {f['allowed']:.1f} min allowed)."
    b = "All P1 incidents were resolved in time." if not f["late"] else f"Resolution target missed on {join(i[0] for i in f['late'])} (over {c['limit']}h)."
    return f"{a} {b} Overall: SLA {'met' if f['up_ok'] and not f['late'] else 'breached'}."


def s_short(rng, c, f):
    if f["up_ok"] and not f["late"]: return f"Yes, both targets were met. Uptime came to {f['up']:.2f}%."
    r = ([] if f["up_ok"] else [f"uptime was only {f['up']:.2f}%"]) + ([f"{join(i[0] for i in f['late'])} took longer than {c['limit']} hours"] if f["late"] else [])
    return "No, " + " and ".join(r) + "."
def s_list(rng, c, f):
    late = {i[0] for i in f["late"]}
    return f"- Uptime: {f['up']:.3f}% (target {c['target']}%): {'pass' if f['up_ok'] else 'fail'}\n" + "\n".join(
        f"- {n}: {hm(t)}: {'fail' if n in late else 'pass'}" for n, t in c["inc"])
def s_budget(rng, c, f):
    d = f["allowed"] - c["down"]
    a = f"The downtime budget was {f['allowed']:.1f} minutes and {c['down']} were used, " + (f"which is inside it" if f["up_ok"] else "which is over it")
    return a + ". " + (f"{join(i[0] for i in f['late'])} went past the {c['limit']}h fix time." if f["late"] else "Every P1 was fixed in time.")
def s_credit(rng, c, f):
    return ("Credits are due" if not f["up_ok"] or f["late"] else "No credits are due") + f". Uptime {'held' if f['up_ok'] else 'did not hold'} at {f['up']:.3f}%, and " + (
        f"{join(i[0] for i in f['late'])} missed the {c['limit']}h limit." if f["late"] else "no P1 missed its limit.")


STYLES = {"train": [s_short, s_list, s_budget], "ood": [s_credit, s_budget]}


def make(rng, split):
    sp = "ood" if split == "ood" else "train"
    c = {"days": rng.choice([7, 28, 30, 31, 90]), "target": rng.choice([99, 99.5, 99.9, 99.95]), "limit": rng.choice([2, 4, 8, 12]), "svc": rng.choice(SVC[sp])}
    allow = c["days"] * 1440 * (100 - c["target"]) / 100
    while True:
        c["down"] = max(1, round(allow * rng.choice([rng.uniform(.2, .93), rng.uniform(1.07, 2.5)])))
        if abs(c["down"] - allow) > .5: break
    ids = rng.sample(range(100, 999), rng.randint(1, 3))
    c["inc"] = [(f"INC-{i}", round(c["limit"] * 60 * rng.choice([rng.uniform(.2, .95), rng.uniform(.2, .95), rng.uniform(1.05, 2)]))) for i in ids]
    f = facts(c)
    prompt = f"{rng.choice(ASK[sp])} {c['svc'].capitalize()}, {c['days']} days. Targets: {c['target']}% uptime, P1 fixed within {c['limit']}h. Downtime: {c['down']} min. P1 fix times: " + ", ".join(f"{n} {hm(t)}" for n, t in c["inc"]) + "."
    st = STYLES[sp]
    good = good_text(rng, st, lambda s: s(rng, c, f), reference(c, f))
    if rng.random() < .07:
        kind, bad = "hedge", rng.choice(HEDGE[sp])
    else:
        g = dict(f); late = {x[0] for x in f["late"]}
        kind = rng.choice(["uptime_flip", "incident_error", "both_flip", "wrong_uptime"])
        if kind in ("uptime_flip", "both_flip"): g["up_ok"] = not f["up_ok"]
        if kind in ("incident_error", "both_flip"):
            t = rng.choice(c["inc"]); g["late"] = [i for i in c["inc"] if (i[0] in late) != (i[0] == t[0])]
        if kind == "wrong_uptime":
            d = 100 - f["up"]; g["up"] = 100 - d * rng.choice([.1, .3, 3, 10]); g["up_ok"] = g["up"] >= c["target"]
        bad = visible_error(rng, st, lambda s, x: s(rng, c, x), lambda x: reference(c, x), f, g)
    good, _ = dress(rng, good, sp, False)
    bad, cl = dress(rng, bad, sp, True)
    return {"prompt": prompt, "truth": reference(c, f), "chosen": good, "rejected": bad, "error": kind + ("+claim" if cl else ""), "rule": "sla"}
