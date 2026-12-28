# Evaluator adapters (work in progress)

Test pairs for three Telegraph judgment families. Every reference answer is computed by code.

- `VULNERABILITY_TRIAGE`: rank known CVEs by a rule written in the question (first target)
- `INVOICE_LEDGER_RECONCILE`: three-way match
- `SLA_COMPLIANCE`: uptime and fix times against a target

No adapter has been trained yet, so there are no model results here.

```bash
cd adapters
python3 -m unittest discover -s tests
python3 -m pairgen VULNERABILITY_TRIAGE runs/VULNERABILITY_TRIAGE
```

`data/cves.jsonl` holds 4,000 records (id, CVSS v3.1 vector, base score, exploited or not) taken from the NVD API on
2026-12-28. The exploited flag is CISA KEV data (CC0). This product uses the NVD API but is not endorsed or certified by the NVD.
