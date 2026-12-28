import json, random, unittest
from pathlib import Path
from pairgen.__main__ import FAMILIES, build
from pairgen.cvss import base_score
from pairgen import vuln_triage as V


class Pairs(unittest.TestCase):
    def test_cvss_matches_nvd(self):
        rows = [json.loads(l) for l in V.DATA.read_text().splitlines()]
        self.assertEqual(len(rows), 4000)
        self.assertEqual([r["id"] for r in rows if base_score(r["vector"]) != r["score"]], [])

    def test_repeatable_and_valid(self):
        for f in FAMILIES:
            a = build(f, "test_ood", 150)
            self.assertEqual(a, build(f, "test_ood", 150))
            for r in a:
                self.assertLessEqual(len(r["truth"]), 700)
                self.assertNotEqual(r["truth"], r["rejected"])
                self.assertNotEqual(r["chosen"], r["rejected"])

    def test_no_test_cve_in_training(self):
        ids = lambda rows: {w for r in rows for w in __import__("re").findall(r"CVE-\d+-\d+", r["prompt"])}
        f = "VULNERABILITY_TRIAGE"
        self.assertFalse(ids(build(f, "train", 400)) & ids(build(f, "test_iid", 300) + build(f, "test_ood", 300)))

    def test_reference_order_follows_the_rule(self):
        # independent check: read the facts back from the prompt text and sort them again
        import re
        for r in build("VULNERABILITY_TRIAGE", "test_iid", 300):
            fs = []
            for i, s, rest in re.findall(r"(CVE-\d+-\d+) \(CVSS ([\d.]+)([^)]*)\)", r["prompt"]):
                fs.append((i, float(s), "not in KEV" not in rest, 0 if "critical asset" in rest else 1 if "standard" in rest else 2))
            key = {"cvss": lambda f: -f[1], "kev_cvss": lambda f: (not f[2], -f[1]),
                   "asset_kev_cvss": lambda f: (f[3], not f[2], -f[1]), "kev_asset_cvss": lambda f: (not f[2], f[3], -f[1])}[r["rule"]]
            self.assertEqual([f[0] for f in sorted(fs, key=key)], re.findall(r"CVE-\d+-\d+", r["truth"]))

    def test_errors_are_visible(self):
        # the same facts in the same style must not be labelled both right and wrong
        for f in FAMILIES:
            for r in build(f, "train", 800):
                self.assertNotIn(r["rejected"], (r["truth"], r["chosen"]))


if __name__ == "__main__":
    unittest.main()
