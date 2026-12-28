# Evidence

| Claim | Where to check | Status |
|---|---|---|
| The test sets were fixed before any scoring | commits `7e2bb64` (made-up sets) and `721ed9d` (real answers, final version), `data/frozen/SHA256SUMS` | done |
| Labels do not come from a model | `tests/test_pairs.py`: a second reader, written apart, checks 4,000 amounts and 4,000 dates | done |
| Real wrong answers | `data/real/`: 800 answers from four open models, with the question and the known values | done |
| Comparison with the shared model and registration 889 | `results/frozen_tests.txt`, `results/after_training_tests.txt` | done |
| The adapter runs in the official engine | 12 inputs, largest difference 0.00002 from the ONNX graph; kit commit `5a91ed1`, engine sha256 `95436331…369bf` | done |
| Use through the Telegraph MCP | `data/mcp/asks.jsonl`: 10 paid asks on 2026-12-28 (UTC), Sepolia, server 2.4.4, each with its signal hash and billing record | done |
| Public runnable endpoint | - | not done |
| Registration on Sepolia | - | not done |
| Win in the hidden competition | - | not known; results come several days after registration |

Kit note: we raised go-ethereum to 1.16.9 and x/crypto to 0.62.0 before building. A Trivy scan of its Go modules then showed 0 High or Critical findings
(13 before). We did not install the kit's Python packages.
