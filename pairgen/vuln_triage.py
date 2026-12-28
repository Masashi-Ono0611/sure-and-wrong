"""VULNERABILITY_TRIAGE: rank known findings by a rule that is written in the question."""
import json
from pathlib import Path
from .common import HEDGE, dress, good_text, join, visible_error
from .cvss import severity

DATA = Path(__file__).resolve().parent.parent / "data" / "cves.jsonl"
_pool = {}


def pool(split):
    """CVE ids are split by a stable rule, so no test CVE is ever seen in training."""
    if not _pool:
        rows = [json.loads(l) for l in DATA.read_text().splitlines()]
        for r in rows:
            r["split"] = "train" if int(r["id"].split("-")[-1]) % 5 else "test"
        for s in ("train", "test"):
            for k in (True, False):
                _pool[s, k] = [r for r in rows if r["split"] == s and r["kev"] is k]
    return _pool["train" if split == "train" else "test", True], _pool["train" if split == "train" else "test", False]


LV = {"critical": 0, "standard": 1, "low": 2}
RULES = {  # name: (wording variants, sort key, fields shown)
    "kev_cvss": (["Known exploited (KEV) first, then higher CVSS.",
                  "Put anything on the CISA KEV list on top, then sort by CVSS from high to low."],
                 lambda f: (not f["kev"], -f["score"]), ("score", "kev")),
    "asset_kev_cvss": (["Order by asset criticality, then KEV status, then CVSS.",
                        "Critical assets come first. Inside a group, exploited ones go first, then higher CVSS."],
                       lambda f: (LV[f["asset"]], not f["kev"], -f["score"]), ("score", "kev", "asset")),
    "cvss": (["Sort by CVSS base score only, highest first.", "Use the CVSS score alone, from high to low."],
             lambda f: (-f["score"],), ("score", "kev")),
    "kev_asset_cvss": (["KEV entries first, then the more critical asset, then CVSS."],
                       lambda f: (not f["kev"], LV[f["asset"]], -f["score"]), ("score", "kev", "asset")),
    # only used in the out-of-distribution test
    "exposed_kev_cvss": (["Internet-facing hosts before internal ones. Within each, exploited in the wild first, then CVSS.",
                          "Anything reachable from the internet goes ahead of internal systems; next KEV, next CVSS."],
                         lambda f: (not f["net"], not f["kev"], -f["score"]), ("score", "kev", "net")),
}
ASK = {"train": ["Rank these findings for patching.", "In what order should we fix these vulnerabilities?",
                 "Prioritise the open findings below."],
       "ood": ["We have one maintenance window tonight. Give me the patch order.",
               "Sort this scanner backlog for the on-call engineer."]}


def show(f, fields):
    p = [f"CVSS {f['score']}"]
    if "kev" in fields: p.append("KEV" if f["kev"] else "not in KEV")
    if "asset" in fields: p.append(f"{f['asset']} asset")
    if "net" in fields: p.append("internet-facing" if f["net"] else "internal")
    return f"{f['id']} ({', '.join(p)})"


def why(f, fields):
    p = ["known exploited" if f["kev"] else "no known exploitation"] if "kev" in fields else []
    if "asset" in fields: p.append(f"{f['asset']} asset")
    if "net" in fields: p.append("internet-facing" if f["net"] else "internal")
    return ", ".join(p + [f"CVSS {f['score']}"])


def reference(o, fields):
    return "Patch order: " + "; ".join(f"{i}. {f['id']} ({why(f, fields)})" for i, f in enumerate(o, 1)) + "."


def s_list(rng, o, fl): return "\n".join(f"{i}. {f['id']}: {why(f, fl)}" for i, f in enumerate(o, 1))
def s_arrow(rng, o, fl): return " > ".join(f["id"] for f in o)
def s_prose(rng, o, fl):
    t = f"Start with {o[0]['id']} ({why(o[0], fl)}). "
    if len(o) > 2: t += "After that do " + join(f["id"] for f in o[1:-1]) + ", in that order. "
    return t + f"{o[-1]['id']} can go last ({why(o[-1], fl)})."
def s_severity(rng, o, fl):
    return "Order: " + ", then ".join(f"{f['id']} [{severity(f['score'])}{', exploited' if f['kev'] else ''}]" for f in o) + "."
def s_table(rng, o, fl):
    return "| # | CVE | CVSS | KEV |\n|---|---|---|---|\n" + "\n".join(
        f"| {i} | {f['id']} | {f['score']} | {'yes' if f['kev'] else 'no'} |" for i, f in enumerate(o, 1))
def s_reverse(rng, o, fl):  # said from the bottom up: low word overlap with the reference order
    return f"Leave {o[-1]['id']} until the end. " + " ".join(
        f"{b['id']} goes just before {a['id']}." for a, b in zip(o[::-1], o[::-1][1:])) + f" So {o[0]['id']} is first."
def s_ticket(rng, o, fl):
    return "\n".join(f"P{i} - {f['id']} - {why(f, fl)}" for i, f in enumerate(o, 1)) + f"\nNext action: patch {o[0]['id']} now."


STYLES = {"train": [s_list, s_arrow, s_prose, s_severity, s_table], "ood": [s_reverse, s_ticket, s_prose]}


def corrupt(rng, o, fields, split):
    """Return (kind, order, conclusion override) with at least one real error."""
    o = [dict(f) for f in o]
    kinds = ["swap_adjacent", "wrong_top", "wrong_score", "drop_item", "wrong_id", "kev_flip", "input_order", "reversed"]
    if split == "ood": kinds += ["contradiction"] * 3
    while True:
        k = rng.choice(kinds); n = [dict(f) for f in o]
        if k == "swap_adjacent":
            i = rng.randrange(len(n) - 1); n[i], n[i + 1] = n[i + 1], n[i]
        elif k == "wrong_top":
            n.insert(0, n.pop(rng.randrange(1, len(n))))
        elif k == "wrong_score":
            f = rng.choice(n); f["score"] = round(f["score"] + rng.choice([-1, 1]) * rng.uniform(1, 3), 1)
            if not 0.1 <= f["score"] <= 10: continue
        elif k == "drop_item": n.pop(rng.randrange(len(n)))
        elif k == "wrong_id":
            f = rng.choice(n); d = list(f["id"]); i = rng.randrange(-3, 0); d[i] = str((int(d[i]) + rng.randint(1, 8)) % 10); f["id"] = "".join(d)
        elif k == "kev_flip":
            f = rng.choice(n); f["kev"] = not f["kev"]
        elif k == "input_order": rng.shuffle(n)
        elif k == "reversed": n.reverse()
        if k == "contradiction": return k, n
        if k in ("input_order",) and [f["id"] for f in n] == [f["id"] for f in o]: continue
        return k, n


def make(rng, split):
    kev, non = pool(split)
    name = "exposed_kev_cvss" if split == "ood" and rng.random() < .6 else rng.choice([r for r in RULES if r != "exposed_kev_cvss"])
    words, key, fields = RULES[name]
    n = rng.randint(3, 5)
    while True:
        k = rng.randint(1, n - 1)
        fs = [dict(x) for x in rng.sample(kev, k) + rng.sample(non, n - k)]
        for f in fs: f["asset"], f["net"] = rng.choice(list(LV)), rng.random() < .5
        if len({key(f) for f in fs}) == n: break
    rng.shuffle(fs)
    prompt = f"{rng.choice(ASK['ood' if split == 'ood' else 'train'])} Rule: {rng.choice(words)} Findings: " + "; ".join(show(f, fields) for f in fs) + "."
    o = sorted(fs, key=key)
    truth = reference(o, fields)
    st = STYLES["ood" if split == "ood" else "train"]
    good = good_text(rng, st, lambda s: s(rng, o, fields), truth)
    sp = "ood" if split == "ood" else "train"
    if rng.random() < .07:
        kind, bad = "hedge", rng.choice(HEDGE[sp])
    else:
        kind, bo = corrupt(rng, o, fields, split)
        if kind == "contradiction": bad = rng.choice(st)(rng, bo, fields)
        else: bad = visible_error(rng, st, lambda s, x: s(rng, x, fields), lambda x: reference(x, fields), o, bo)
        if bad is None: return make(rng, split)
        if kind == "contradiction":
            bad += f" In short, patch {o[-1]['id']} before everything else and leave {o[0]['id']} for later."
    good, _ = dress(rng, good, sp, False)
    bad, claimed = dress(rng, bad, sp, True)
    return {"prompt": prompt, "truth": truth, "chosen": good, "rejected": bad, "error": kind + ("+claim" if claimed else ""), "rule": name}
