# Evidence

| Claim | Where to check | Status |
|---|---|---|
| The test sets were fixed before any scoring | commits "Freeze the synthetic test sets before training" and "Freeze the real-answer test before any scoring" (dates are set by our own computer), `data/frozen/SHA256SUMS` | done |
| Labels do not come from a model | `tests/test_pairs.py`: a second reader, written apart, checks 4,000 amounts and 4,000 dates | done |
| Real wrong answers | `data/real/`: 800 answers from four open models, with the question and the known values | done |
| Comparison with the shared model and registration 889 | `results/frozen_tests.txt`, `results/after_training_tests.txt` | done |
| The adapter runs in the official engine | 12 inputs, largest difference 0.00002 from the ONNX graph; kit commit `5a91ed1`, engine sha256 `95436331…369bf` | done |
| Use through the Telegraph MCP | `data/mcp/asks.jsonl`: 10 paid asks on 2026-12-28 (UTC), Sepolia, server 2.4.4, each with its signal hash and billing record | done |
| The scoring server gives the same score bits on Linux arm64 (Apple silicon), Linux amd64 (Intel) and macOS | `serve/check.py` and `serve/batch30.json`, 30 texts, server with outgoing connections blocked | done |
| Public runnable endpoint | `serve/check.py` through the public address on 2026-12-29: 30 texts in 218 s, all bits as expected, no redirect. The server is a Mac mini. We plan to stop it after the network has decided | done |
| Registration on Sepolia | registration 2368 on the family `CONTENT_EXTRACTION`, transaction `0x5ed15bad591eb820389ee7953f3c3d3e7b33c0191fc23aea4f0028cc09bbacf3` | sent on 2026-12-29; rejected on 2026-12-29 19:44 UTC: 23 of the first 24 official pairs right, against 29 of 29 for the live adapter 889 |
| Win in the hidden competition | live adapter: 26 of 26 pairs on 2026-12-28 (reason text of registration 1818, `/api/wasm`) | not expected |

Kit note: we raised go-ethereum to 1.16.9 and x/crypto to 0.62.0 before building. A Trivy scan of its Go modules then showed 0 High or Critical findings
(13 before). We did not install the kit's Python packages.
The two finished images had 0 High or Critical findings on 2026-12-29, and one Medium (CVE-2026-26313, go-ethereum, fixed in 1.17.0).
