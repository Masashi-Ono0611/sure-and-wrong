"""Send one validator-sized batch to the scoring server. Every score must have exactly the expected bits. Uses only Python itself.

python3 serve/check.py http://127.0.0.1:8080

batch30.json holds 30 tokenised texts from data/frozen/test_ood.jsonl (one is repeated to fill 512 tokens) and the bits we got from Telegraph's
server on arm64, amd64 and macOS. The released ONNX graph gives the same 30 scores to within 0.0001.
"""
import json, sys, time, urllib.error, urllib.request
from pathlib import Path

LIMIT_S, MIB = 1800, 2**20


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None  # a validator does not follow redirects


def post(url, body):
    req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=LIMIT_S) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, e.read()


def need(ok, text):
    if not ok: sys.exit("FAIL " + text)
    print("ok  ", text)


def main(url):
    d = json.loads((Path(__file__).parent / "batch30.json").read_text()); ids, want = d["ids"], d["score_bits"]
    t = time.time(); code, body = post(url, json.dumps({"batch": d["batch"], **ids}).encode()); took = time.time() - t  # first, so a cold start counts
    need(code == 200, f"30 texts, status {code}"); r = json.loads(body)
    need(took < LIMIT_S, f"{took:.0f} s, start-up included")
    need({k: r.get(k) for k in ids} == ids, "the server names our adapter, the model and the tokenizer")
    need([x.get("score") for x in r["results"]] == want, "all 30 scores have the expected bits, in order")
    # Spaces go in front: the server stops reading where the JSON ends.
    one = json.dumps({"batch": d["batch"][:1], **ids}).encode()
    code, body = post(url, one.rjust(MIB - 1024)); need(code == 200 and json.loads(body)["results"][0]["score"] == want[0], "a body just under 1 MiB is accepted")
    for name, bad in (("over 1 MiB", one.rjust(MIB + 1)), ("no batch", b"{}"), ("not JSON", b"x")):
        code = post(url, bad)[0]; need(code == 400, f"{name}: refused with {code}")


if __name__ == "__main__":
    if len(sys.argv) != 2: sys.exit(__doc__)
    main(sys.argv[1])
