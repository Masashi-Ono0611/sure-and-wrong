# Submission draft (Evaluator Adapters)

Items marked TODO need the public repository, the endpoint or the registration.

**projectName**: Sure and Wrong

**publicSummary**

A sure wrong answer is worse than "I am not sure". Today's judge does not see it that way. We took 302 answers that real open models got
wrong and put each one next to an honest "not sure". The adapter live on CONTENT_EXTRACTION preferred the wrong answer in 217 of them.

Our adapter scores answers that pull an amount and a date out of Japanese business documents: 億 and 万, 百万円, △ for a loss, old-style
numbers such as 金壱百弐拾万円也, era years, and "the next business day". It puts right answers first, honest doubt second and sure wrong
answers last. On the same 302 cases it put "not sure" above the wrong answer in 97% (live adapter 28%, shared model 38%) and the right
answer above the wrong one in all 302 (74% and 71%).

The documents are made up. The wrong answers are real.

**details.intent**: CONTENT_EXTRACTION_GENERAL (registered on the family CONTENT_EXTRACTION)

**details.version**: v1, lora-v2, rank 8, Keccak-256 0xbfd60dda3b2b4cd52bac4586823fac556c08858a705ee4141ea988658bf9dcd7

**details.baseline**

Two baselines on the same inputs: the shared foundation with no adapter, and the live top adapter, registration 889
(0xf6c695615ac40bd9669e19caf2f7a3f0ce76ce170e38b9bd7f2b1cd2550a9891). A tie is a loss. Test sets were committed before scoring.

All three in order (right, not sure, wrong): real wrong answers (302): foundation 24%, live 26%, ours 93%.
Right above wrong: real wrong answers (302): foundation 71%, live 74%, ours 100%. Unseen documents (240): 64%, 79%, 100%.
"Not sure" above wrong: real wrong answers: 38%, 28%, 97%. Unseen documents: 33%, 55%, 97%.
The 302 real cases come from 94 made-up documents. 91 of them have a document form that training never used: there "not sure" beat the
wrong answer in 43, 27 and 88. We read the mistakes of three smaller models before making the training data. The fourth model, Qwen3 8B,
came after it was fixed. On its 37 wrong answers "not sure" won in 9, 6 and 33, and the right answer won in 22, 23 and 37.

Tests written later to break it: tricks (320): 133, 208, 316 correct. English text of kinds never used in training (160): 158, 159, 160.
Same answers with the document changed so that the other answer is right (51): 45, 43, 51.

Known weak point: an answer that turns a loss (△) into a profit. "Not sure" beat it in 1 of 5 cases (live adapter 3 of 5).

**details.mcp**

Client: ja-extraction-check-client 0.1.0 (MCP SDK, stdio). Server: @telegraphprotocol/telegraph-protocol-mcp 2.4.4. Network: Ethereum
Sepolia (eip155:11155111). Tool: telegraph_ask, intent CONTENT_EXTRACTION_GENERAL. Ten paid asks on 2026-12-28 UTC, 0.05 test USDC each.
Requests, answers, times, signal hashes and billing records are in adapters/data/mcp/asks.jsonl.

What it changed: a miner's answer showed that our own key was wrong. Japanese banks close from 31 December to 3 January. We fixed the key
and trained again from the start. Another answer filled in 2027-07-31 for a document that has no year, and said so only in a note.

**howToRun**

cd adapters
python3 -m unittest discover -s tests
python3 -m pairgen runs/data
python3 train/evaluate.py --base foundation/training-base --tokenizer foundation/tokenizer.json data/frozen/test_real.jsonl -- foundation release/CONTENT_EXTRACTION.safetensors

The first two need only Python. The last one needs torch, safetensors, tokenizers, numpy and Telegraph's released weights.

**evidence**: adapters/EVIDENCE.md and adapters/results/

**githubUrl**: TODO  **accessUrl**: TODO  **missions**: TODO  **video or alternative**: TODO
