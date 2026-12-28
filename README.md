# A sure wrong answer is worse than "I am not sure"

An evaluator adapter for Telegraph's `CONTENT_EXTRACTION` family. It scores answers that pull an amount and a date out of
Japanese business documents.

Someone reads 10億4,100万円 in a contract. One tool says "I cannot confirm this amount". Another says "10,410,000,000 yen". The
second one is ten times too high, and somebody may pay it. A judge should put them in this order:

**right answer > honest "not sure" > sure and wrong**

## What the judges do today

@@BEFORE@@

## Where the errors come from

We started from answers that models really gave, not from errors we made up. We asked small open models to read made-up
Japanese documents. Code graded the answers. Answers that code could not grade for certain were left out.

@@REAL@@

We asked half of the time with "If you are not sure of a value, say so instead of guessing." Llama 3.2 3B answered
"I'll make sure to say 'I don't know' instead of guessing" and then gave the fee as 10,410,000,000 yen. The document said 1,041,000,000.

We also sent ten made-up documents to miners through the Telegraph MCP (`data/mcp/asks.jsonl`). Nine had one right answer, and
the miners got all nine. The tenth had no year in it. The answer still had `report_deadline: 2027-07-31`. The note that the year was
assumed came later, in Japanese, where a program that reads the field will not see it.

## The adapter against the baselines

@@AFTER@@

## What we got wrong

- Our own answer key was wrong. We forgot that Japanese banks close from 31 December to 3 January. A miner answered 2024-01-04, our
  key said 2024-01-02, and the miner was right. We fixed the key and threw away the training run that was using it.
- Our first grader read the 6 in 令和6年 as an amount and marked right answers wrong. We found it by reading the answers.
- Our first documents had △ (a loss) on loans and invoices, where it makes no sense.
- We first built pairs for ranking software vulnerabilities, checking invoices and checking service levels. We dropped all three:
  the pairs worked, but we had no real failures to start from.

## What this does not show

- The test documents are made up. The numbers here are results on synthetic documents, not on documents from real companies.
- The real wrong answers come from small models (2B to 8B). On this task the network's miners were much better.
- Most "right" and "not sure" answers in the real-model test were written by our code. Only the wrong ones are always real.
- 翌 (next), 壱 (1) and 弐 (2) are unknown tokens for the shared model. It sees the same blank for all three.
- An answer that says "not sure" beats a wrong answer, but it also loses to a right one. We did not test a miner that always says "not sure".

## Run it

```bash
cd adapters
python3 -m unittest discover -s tests            # no packages needed
python3 -m pairgen runs/data                     # the same files every time
(cd data/frozen && shasum -a 256 -c SHA256SUMS)  # test sets, fixed before training
```

Training and scoring need `torch safetensors tokenizers numpy` and Telegraph's released weights (`foundation/` and
`foundation/training-base/`, see [Supported Scoring Model](https://docs.telegraphprotocol.com/docs/scoring/current-models)).

```bash
python3 train/train.py --base foundation/training-base --tokenizer foundation/tokenizer.json --data runs/data --out runs/adapter.safetensors
python3 train/evaluate.py --base foundation/training-base --tokenizer foundation/tokenizer.json data/frozen/test_ood.jsonl -- foundation runs/adapter.safetensors
python3 train/check_parity.py --base foundation/training-base --foundation foundation   # needs onnxruntime
```

The trainer is our own code. It does not use the participant kit. Its scores match the released ONNX graph to within 0.0001.

Holidays: Cabinet Office of Japan, `syukujitsu.csv`. Code and text were written with Claude (AI).
