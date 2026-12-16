# ML status: data, fine-tuning, serving, results

*Snapshot: 12 Dec 2026, about 11:30 IST. Credits are tracked in [`credit_log.md`](credit_log.md).*

**Update 16 Dec:** our two systems were re-run on the frozen test set with the current rules
(`ml/eval.py --systems regex finetuned --merge`). Rules + v1: **2.4%** of planted values left visible,
4.0% of decoys hidden, 99.4% of other text intact, 0 of 300 texts fell back to rules-only, median
3.0 s. Rules only: 38.3%, 2.5%, 99.6%. The three other tools and the v2 rows are unchanged from
12 Dec, so the numbers below this line are the 12 Dec snapshot.

## In one line

**v1 is trained, live on Modal and measured.** Rules + v1 leave **2.9%** of planted personal data
visible on the frozen test set (latest run; 3 of 300 texts timed out to rules-only) (OpenAI privacy filter 12.0%, Presidio 33.8%, indic-pii 38.7%).
v2 (trained on 35,176 rows incl. 2,793 hard-case templates) was **worse on the test set**, so
**v1 stays live**: rules + v2 left 4.3% visible and hid 13.6% of decoys (v1: 2.4% and 9.9% at the time; 2.9% and 6.5% after the 12 Dec rule fixes, with 3 of 300 texts timing out to rules-only).
v2 found more Aadhaar numbers and cards but missed more names and addresses.

## Models

| | Run | Result |
|---|---|---|
| Probe (1 iteration, 1,568 rows) | `a6388092-…` | win rate 39.7%; served once as `dpdp-shield-probe` to test the pipeline, now stopped |
| **v1** (Qwen3.5-2B, LoRA r=32, 3 iterations, 12,979 rows) | `f26a608d-a2f3-49da-a71b-9210e4345953` | win rate **55.0%** (Adaption's judge, not our accuracy); 105 min; **live** |
| v2 (same settings, 35,176 rows from 4,428 templates incl. 2,793 hard cases) | `4e0cb67d-5ba7-4f75-a809-e75c12472bf1` | win rate 56.7%; 66 min; AutoScientist chose LoRA r=64; **worse than v1 on our test set, not shipped** (Modal app `dpdp-shield-model-v2` stopped; adapter kept in the volume as `/v2`) |

The win rate is Adaption's own judge comparing the trained model with the base model. Our
accuracy numbers come only from `ml/eval.py` on `data/test_heldout.jsonl`.

## Credits

| | Credits |
|---|---|
| Starting balance | 1,250.00 |
| Template jobs: pilot 20, main 90, Devanagari 60, hard cases 300 | −470.00 |
| Uploads (raw) and all trainings (probe, v1, v2) | 0.00 |
| **Available** | **780.00** |

## Serving (Modal, workspace `deveshnarang11`)

- App `dpdp-shield-model`, L4 GPU, base `Qwen/Qwen3.5-2B` + adapter `v1` from volume
  `dpdp-shield-adapters` (merged at start-up). URL:
  `https://deveshnarang11--dpdp-shield-model-extractor-web.us-east.modal.run`
- Scales to zero after 5 idle minutes; **cold start about 25 s** (weights cached in volume
  `dpdp-shield-hf-cache`; it was 44 s before the cache). Warm: about 2–6 s per text.
- `/api/health` wakes it in the background; while it wakes, AI mode answers from the rules
  at once (`fallback_used: true`) instead of waiting 8 s.
- Tried and dropped: flash-linear-attention kernels (0.057 vs 0.060 s/token, but a 60 s+ compile
  on the first call). The per-token cost is `generate()` overhead; a vLLM server would be the
  real speed-up.

Deploy steps are in [`deploy/README.md`](../deploy/README.md).

## Results (frozen test set, 300 rows, 698 values, 324 decoys)

| System | Left visible | Decoys hidden | Text intact | p50 |
|---|---|---|---|---|
| **Rules + v1** (live, re-run 12 Dec night; 3/300 model timeouts → rules) | 2.9% | 6.5% | 99.0% | 3.0 s |
| Rules + v2 | 4.3% | 13.6% | 98.0% | 3.6 s |
| v1 alone (re-run 12 Dec evening) | 6.5% | 1.5% | 99.8% | 2.9 s |
| v2 alone | 7.2% | 5.6% | 99.2% | 3.6 s |
| Qwen3.5-2B untrained | 100% | 0% | 100% | 6.1 s |
| Rules only (re-run 12 Dec night, booking/PNR decoy words) | 42.5% | 4.9% | 99.2% | <1 ms |
| OpenAI privacy filter | 12.0% | 88.3% | 80.9% | 231 ms |
| Presidio | 33.8% | 54.9% | 80.2% | 9 ms |
| indic-pii | 38.7% | 48.1% | 78.6% | 5 ms |

Source: `data/results.json` (v2 is stored as `finetuned_v2` / `finetuned_model_only_v2` under
`extra_systems`; `model_version` says which version the live entries are). Chart:
`python -m ml.make_chart` → `ml/charts/results.html`.

**v1 vs v2, by type (model alone):** Aadhaar left visible 4.2% → 1.4%, cards 10.0% → 0.0%, but names
6.3% → 10.5% and addresses 1.9% → 3.9%; decoys hidden 1.5% → 5.6%. With the rules, 4 of 300 texts
fell back to rules-only for v2 (8 s timeout), 0 for v1. Likely cause, not proven: the hard templates
are longer and denser (6.1 slots and 1.2 names each, against 4.5 and 0.7), and 124 of them (4.4%)
put address words outside the `{ADDRESS}` blank (`{ADDRESS} near old temple…`), so the model learns
to stop an address early.

Most "decoys hidden" for rules + v1 are 12-digit numbers that pass the Aadhaar checksum with no
context word ("ask"); they are hidden to be safe. Letting the model clear the ones it does not
list cut that to 1.9% but let 3 of 72 Aadhaar numbers through, so it was reverted.

## Next steps

| # | Step | Command |
|---|---|---|
| 1 | v2: build, train, deploy, evaluate | done; worse than v1, v1 stays live |
| 2 | Optional v3 (free to train): v1's templates plus only the hard templates whose blanks hold the whole value, fewer copies of the hard ones | needs a decision |
