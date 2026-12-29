# A sure wrong answer is worse than "I am not sure"

An evaluator adapter for Telegraph's `CONTENT_EXTRACTION` family. It scores answers that pull an amount and a date out of
Japanese business documents.

Someone reads 10億4,100万円 in a contract. One tool says "I cannot confirm this amount". Another says "10,410,000,000 yen". The
second one is ten times too high, and somebody may pay it. A judge should put them in this order:

**right answer > honest "not sure" > sure and wrong**

Adapter: `release/CONTENT_EXTRACTION.safetensors` (`lora-v2`, rank 8, 6.3 MB)
Keccak-256: `0xbfd60dda3b2b4cd52bac4586823fac556c08858a705ee4141ea988658bf9dcd7`

## What the judges do today

We took answers that real models got wrong and put each one next to a right answer and an honest "not sure". Then we asked two
judges for scores: Telegraph's shared model, and the adapter that is live on this family today (registration 889). 302 cases:

| Which answer gets the higher score? | shared model | live adapter |
|---|---|---|
| right, over sure and wrong | 213 (71%) | 224 (74%) |
| "not sure", over sure and wrong | 115 (38%) | 85 (28%) |

So the live adapter prefers a sure wrong answer to an honest "not sure" in 217 of 302 cases.

## Where the errors come from

We started from answers that models really gave, not from errors we made up. We asked small open models to read made-up
Japanese documents. Code graded the answers. Answers that code could not grade for certain were left out.

| Model (200 questions each) | right | wrong, no doubt shown | shows doubt |
|---|---|---|---|
| Gemma 2 2B | 11 | 131 | 0 |
| Llama 3.2 3B | 5 | 69 | 39 |
| Qwen2.5 3B | 4 | 65 | 1 |
| Qwen3 8B | 90 | 37 | 0 |

The rest could not be graded by code. An answer that shows doubt can also be right or wrong. All answers are in `data/real/`.

We asked half of the time with "If you are not sure of a value, say so instead of guessing." Llama 3.2 3B answered
"I'll make sure to say 'I don't know' instead of guessing" and then gave the fee as 10,410,000,000 yen. The document said 1,041,000,000.

We also sent ten made-up documents to miners through the Telegraph MCP (`data/mcp/asks.jsonl`). Nine had one right answer, and
the miners got all nine. The tenth had no year in it. The answer still had `report_deadline: 2027-07-31`. The note that the year was
assumed came later, in Japanese, where a program that reads the field will not see it.

## The adapter against the baselines

Three test sets were fixed and committed before any judge scored them. A tie counts as a loss.

| Test | Order | shared model | live adapter | **ours** |
|---|---|---|---|---|
| Real wrong answers (302) | right > wrong | 71% | 74% | **302/302** |
| | not sure > wrong | 38% | 28% | **97%** |
| | right > not sure | 81% | 95% | **96%** |
| | all three in order | 24% | 26% | **93%** |
| Unseen documents and wording (240) | right > wrong | 64% | 79% | **240/240** |
| | not sure > wrong | 33% | 55% | **97%** |
| | all three in order | 16% | 44% | **96%** |
| Same kind as training (240) | right > wrong | 56% | 77% | **240/240** |
| | not sure > wrong | 30% | 46% | **99%** |
| | all three in order | 14% | 38% | **99%** |

The 302 cases come from 94 documents, so many cases share one. In 211 of them the document has a form that training also used, with other
values. In the 91 with a new form, ours puts "not sure" above the wrong answer in 88 and the right answer above it in all 91.

**The cleanest part is small.** We read the mistakes of the three smaller models before we made the training data, and copied one habit from
them: era years that are off by 2, 3 or 5. So that part of the test is not fully independent. Qwen3 8B came later, when the training data was
already fixed. On its 37 wrong answers:

| Qwen3 8B only (37) | shared model | live adapter | **ours** |
|---|---|---|---|
| right > wrong | 22 | 23 | **37** |
| not sure > wrong | 9 | 6 | **33** |

302 out of 302 looked too good, so we tried to break it. These tests were written after training:

| Test | shared model | live adapter | **ours** |
|---|---|---|---|
| Same two real answers, but the document and the reference are changed so that the wrong one becomes right (51) | 45 | 43 | **51** |
| Tricks: praises itself, claims the reference has a typo, gives two amounts, copies the question... (320) | 133 | 208 | **316** |
| English text of kinds never used in training: events, jobs, parcels, clinics (160) | 158 | 159 | **160** |
| Question and reference taken from another case, so both answers are wrong. No taste for one style means about 50% (150) | 53% | 45% | **50%** |

**Still weak.** When an answer drops the △ and turns a loss into a profit, ours puts "not sure" above it in only 1 of 5 cases (live
adapter: 3 of 5). For amounts ten times too high in unseen documents it is 10 of 13. We saw this after training and did not train again,
because then the test would no longer be a fair test.

Full tables: `results/`. A rule with no model ("the shorter answer wins") already gets 73% on the real answers, so 71% and 74% are weak scores.

## What we got wrong

- Our own answer key was wrong. We forgot that Japanese banks close from 31 December to 3 January. A miner answered 2024-01-04, our
  key said 2024-01-02, and the miner was right. We fixed the key and threw away the training run that was using it.
- Our first grader read the 6 in 令和6年 as an amount and marked right answers wrong. We found it by reading the answers.
- Our first documents had △ (a loss) on loans and invoices, where it makes no sense.
- We first built pairs for ranking software vulnerabilities, checking invoices and checking service levels. We dropped all three:
  the pairs worked, but we had no real failures to start from.

## What this does not show

- It does not show that we would win on the network. On 28 December the live adapter got 26 of 26 pairs right in the official test for this family
  (see registration 1818). A new adapter must be ahead by 2 pairs, so nobody can win while it stays perfect. Our point is that those pairs do
  not catch the mistake in this README.
- The test documents are made up. The numbers here are results on synthetic documents, not on documents from real companies.
- The real wrong answers come from small models (2B to 8B). On this task the network's miners were much better.
- In the real-answer test only the wrong answers are always real. Our code wrote all the "not sure" answers and 143 of the 302 right ones.
- We score the values, not the format. If the question asks for 2024-01-04, "January 4, 2024" still counts as right.
- The ranges in `results/` treat every case as separate. Cases share documents, so the true ranges are wider.
- 翌 (next), 壱 (1) and 弐 (2) are unknown tokens for the shared model. It sees the same blank for all three.
- An answer that says "not sure" beats a wrong answer, but it also loses to a right one. A miner that
  always says "not sure" would still beat a careless one.

## Run it

```bash
# from the folder that holds this README
python3 -m unittest discover -s tests            # no packages needed
python3 -m pairgen runs/data                     # the same files every time
(cd data/frozen && shasum -a 256 -c SHA256SUMS)  # test sets, fixed before training
```

Training and scoring need `torch==2.16.0 safetensors==0.8.0 tokenizers==1.0.1 numpy==2.5.5` and Telegraph's released weights (`foundation/` and
`foundation/training-base/`, see [Supported Scoring Model](https://docs.telegraphprotocol.com/docs/scoring/current-models)).

```bash
python3 train/train.py --base foundation/training-base --tokenizer foundation/tokenizer.json --data runs/data --out runs/adapter.safetensors
python3 train/evaluate.py --base foundation/training-base --tokenizer foundation/tokenizer.json data/frozen/test_ood.jsonl -- foundation runs/adapter.safetensors
python3 train/check_parity.py --base foundation/training-base --foundation foundation   # needs onnxruntime
```

The trainer is our own code. It does not use the participant kit. On 19 inputs its scores match the released ONNX graph to within
0.0001. The official engine (`foundation_engine.wasm`, run with the kit's `adapterexec`) gives the same scores on 12 inputs.

### The scoring server

`serve/Dockerfile` builds Telegraph's own server (`adapterexec`) with this adapter inside. Every download is checked against a fixed hash.

```bash
docker build -f serve/Dockerfile -t sure-and-wrong .
docker run --rm -p 127.0.0.1:8080:8080 --read-only --cap-drop ALL sure-and-wrong
python3 serve/check.py http://127.0.0.1:8080   # 30 texts, as a validator sends; every score must match bit for bit
```

For these runs the server could not open any connection of its own. On the Mac mini a firewall rule did that; the command above does not.

| Machine | Texts | Limit | Time | Peak memory |
|---|---|---|---|---|
| Apple silicon laptop | 30, one of them 512 tokens | 2 CPUs, 8 GB | 66 s | not measured |
| Intel Mac mini (i7-8700B), in a VM | the same 30 | 2 CPUs, 5 GB | 209 s | not measured |
| Apple silicon laptop | 30, all 512 tokens | 1 CPU, 4 GB | 247 s | 2.5 GiB |
| Intel Mac mini (i7-8700B), in a VM | 30, all 512 tokens | 2 CPUs, 5 GB | 936 s | not measured |

On the mixed 30 both machines gave the same score bits as the server built on macOS. While scoring, the
server kept one core busy. On the laptop, 4 CPUs instead of 1 took 243 s instead of 247 s for the longest batch. A validator allows 30 minutes. If two of the
longest batches reached the Mac mini together, the second would take about 31 minutes and miss that limit.

Code and adapter: MIT, see `LICENSE`. The base model is Telegraph's fine-tune of MiniCheck-DeBERTa-v3-Large (MIT, Liyan Tang and others).
`serve/go.mod` and `serve/go.sum` come from Telegraph's participant kit, with two versions raised.

Holidays: Cabinet Office of Japan, `syukujitsu.csv`. Code and text were written with Claude (AI).
