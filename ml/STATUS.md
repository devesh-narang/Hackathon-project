# ML status: Adaption data build and fine-tuning

*Snapshot: 12 Dec 2026, 00:05 IST. Credits are tracked in [`credit_log.md`](credit_log.md).*

## In one line

All template jobs are done: **1,635 templates → 12,979 training rows**, uploaded for free. The
**main training run** (Qwen3.5-2B, LoRA, 3 iterations) started at 00:03 and is running.

## Credits

| | Credits |
|---|---|
| Starting balance | 1,250.00 |
| Pilot templates (200 rows) | −20.00 |
| Main templates (900 rows) | −90.00 |
| Devanagari/names templates (600 rows) | −60.00 |
| Probe upload (1,568 rows, raw) | 0.00 |
| Main upload (12,979 rows, raw) | 0.00 |
| Main training | not charged yet |
| Probe training | 0.00 charged so far (may be billed later) |
| **Available now** | **1,080.00** |

## Jobs

| Job | Adaption id | Status | Result |
|---|---|---|---|
| Pilot templates, 200 rows | `3117f122-…` | ✅ done (~1 h) | 196/200 valid templates (98%) |
| Main templates, 900 rows | `db057f42-1b42-4991-8f85-8910e014caf2` | ✅ done (~55 min) | 853/900 valid (95%) |
| Devanagari/names templates, 600 rows | `2aee6a65-7a46-4365-8d16-ceb4279cd2bd` | ✅ done (~50 min) | 586/600 valid (98%) |
| Training set upload, 12,979 rows (raw) | `ebfe2e7a-0829-44fd-814d-8d903a6b5676` | ✅ done | 0 credits; 10 templates too close to the test set were removed before filling |
| **Main training** (Qwen3.5-2B, LoRA, 3 iterations) | run `f26a608d-a2f3-49da-a71b-9210e4345953` | ⏳ running since 00:03 | — |
| Probe training (Qwen3.5-2B, LoRA, 1 iteration, 1,568 rows) | run `a6388092-dde4-465a-b251-6281d61198e3` | ✅ done (18 min) | best win rate **39.7%** (Adaption's target is 70%); adapter downloadable |

The win rate is Adaption's own judge comparing the trained model with the base model. It is
**not** our accuracy. Our numbers come only from `ml/eval.py` on `data/test_heldout.jsonl`.

## Decisions made tonight

- **Base model is `Qwen/Qwen3.5-2B`, not 0.8B.** AutoScientist does not offer
  Qwen3.5-0.8B, and 2B is the smallest Qwen3.5 it can train. It is about 2.5× bigger, so CPU
  inference is slower; we have not measured by how much. AGENTS.md §1 is updated; `docs/` (Tanishq's) still says 0.8B in
  DEVESH_TASKS.md and TANISHQ_TASKS.md (deck and video script).
- A third template job was added, focused on Devanagari/mixed script, names, addresses and log
  lines. The pilot had only 9% Devanagari.
- The main training run waits for the full template data, not partial data.
- Commits: Claude Code commits only when Devesh asks, since OxCode is out of credits.

## Things learned about the Adaption API

Details are in [`adaption_api_notes.md`](adaption_api_notes.md).

- **Raw upload is free** and does not change our labels: a download matched all 1,568 rows exactly.
- **Raw upload renames columns** to `original_prompt` / `original_completion`, so training must map
  to those names. `ml/adaption_train.py` now does.
- **Training has no price estimate** in the SDK, and the probe has not been charged so far.
- Invent (template generation) is slow, about 1 h for 200 rows. Training is fast: 18 min for one
  iteration on about 1.5k rows.

## Next steps

| # | Step | Command | Cost | Needs a yes? |
|---|---|---|---|---|
| 1 | Both template jobs land → merged `ml/templates.jsonl` | runs automatically (background) | paid | — |
| 2 | Fill templates → `ml/train.jsonl`, check test-set overlap | `python -m ml.build_train --copies N` | free, local | choose N (8 ≈ 13k rows at ~1,700 templates) |
| 3 | Upload + quality score | `python -m ml.adaption_train upload` then `evaluate` | free | no |
| 4 | Main training (2B, LoRA, 2–3 iterations) | `python -m ml.adaption_train plan`, then `launch --yes` | unknown (no estimate) | **yes** |
| 5 | Check progress | `python -m ml.check_training` | free | no |
| 6 | Download adapter → Modal endpoint → `ml/eval.py` → `data/results.json` | — | Modal credit | later |

## For the app side (Tanishq)

- The API contract in `shared/contract.md` is **unchanged**. The model is still optional: when it
  is slow or down, the API returns the rules-only result with `fallback_used: true`, so the UI
  should keep showing the "rules-only" badge.
- The fine-tuned model is **not deployed yet**. Until it is, every response is rules-only.

## Not committed yet

These are changed locally and will be committed with the training data:

- `ml/adaption_templates.py`: date/time-aware filter, Devanagari job, and merging of all jobs
- `ml/adaption_train.py`: Qwen3.5-2B, probe mode, and the column fix
- `ml/check_training.py`: `--probe` flag
- `ml/adaption_api_notes.md`, `ml/credit_log.md`, `tests/test_adaption_offline.py`, and this file

Raw downloads, probe files and run ids live in `ml/raw/`, which git ignores.
