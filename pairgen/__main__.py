"""python -m pairgen FAMILY OUTDIR  -> train.jsonl, valid.jsonl, test_iid.jsonl, test_ood.jsonl"""
import json, random, sys
from pathlib import Path
from . import invoice_reconcile, sla_compliance, vuln_triage

FAMILIES = {"VULNERABILITY_TRIAGE": vuln_triage, "INVOICE_LEDGER_RECONCILE": invoice_reconcile, "SLA_COMPLIANCE": sla_compliance}
SIZES = {"train": 2400, "valid": 200, "test_iid": 300, "test_ood": 300}


def build(family, split, n):
    rng, seen, rows = random.Random(f"{family}/{split}/v1"), set(), []
    while len(rows) < n:
        r = FAMILIES[family].make(rng, {"valid": "train", "test_iid": "iid", "test_ood": "ood"}.get(split, split))
        if r["prompt"] in seen or r["chosen"] == r["rejected"]: continue
        seen.add(r["prompt"]); rows.append(r)
    return rows


if __name__ == "__main__":
    fam, out = sys.argv[1], Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    for s, n in SIZES.items():
        (out / f"{s}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in build(fam, s, n)))
    print(fam, SIZES)
