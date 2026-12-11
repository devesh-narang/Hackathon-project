# Adaption SDK notes: `adaption==0.21.0`

Read from the installed source in `.venv/Lib/site-packages/adaption/` (11 Dec 2026). Where this
differs from `docs/DEVESH_TASKS.md`, **this file wins**: it is what the code actually accepts.

## Client
```python
from adaption import Adaption

client = Adaption()  # reads ADAPTION_API_KEY from the environment
```
- Base URL: `https://api.prod.adaptionlabs.ai` (can be overridden with `ADAPTION_BASE_URL`).
- We load the key from `.env` with `ml/adaption_client.py`, which never prints it.

## `client.datasets.invent(...)` (resources/datasets/datasets.py)
```python
invent(*, rows: int,                       # required; a target, the result can be a little off
       dataset_prompt: str = omit,          # free text; domains are inferred from it
       name: str = omit,
       training_type: "instruction_dataset" | "preference_pairs" = omit,  # default instruction_dataset
       domains: list[str] = omit, subdomains: list[str] = omit,          # explicit taxonomy
       translate=omit, localize=omit, language_expansion=omit,          # each adds billed rows
       prompt: str = omit,                  # deprecated alias of dataset_prompt
       estimate: bool = omit, idempotency_key: str = omit) -> DatasetInventResponse
```
- Response fields: `estimate`, `id` (null on an estimate), `name`, `domains`, `subdomains`, `rows`,
  `dataset_description`, `constraints` (language and rules read from the prompt), `constraints_status`,
  `status`, `created_at`, **`estimated_credits`**, **`available_credits`**.
- **No duration** is returned by the estimate. Invent pricing is marked "provisional".
- Invent is **retrieval-based**: `dataset_prompt` "drives the semantic search that selects rows"
  from Adaption's catalog. If the prompt can't be mapped onto the catalog, the call is rejected with
  `400` and asks for explicit `domains`/`subdomains` (`client.datasets.invent_domains()` lists them).
- Output: download carries the text in **`enhanced_prompt` / `enhanced_completion`**; `original_*` are null.
- Poll with `client.datasets.get(id)` / `client.datasets.wait_for_completion(id)`.

## `client.datasets.download(dataset_id, *, file_format=...)`
```python
download(dataset_id: str, *, file_format: "csv" | "json" | "jsonl" | "parquet" = omit)  # default csv
    -> BinaryAPIResponse   # .read() / .write_to_file(path); 300 s default timeout
```
- `parquet` returns a `.tar.gz` of shards. CSV/JSON/JSONL are UTF-8 text.
- Works on `succeeded` datasets and on `failed` ones (partial rows).

## `client.datasets.upload_file(...)` (lib/datasets_helpers.py)
```python
upload_file(path, *, name: str | None = None,
            processing_mode: "adapt" | "raw" | None = None,   # default adapt
            column_mapping: {"prompt": str, "completion": str, ...} | None = None)
    -> UploadCompleteByIDResponse
```
- `raw` needs a tabular file (csv/json/jsonl/parquet) **and** `column_mapping`, else `ValueError`.
- `raw` does **not** run the adapt pipeline, so labels are not rewritten.
- **No `estimate` parameter.**

## `client.datasets.get_evaluation(dataset_id)`
```python
get_evaluation(dataset_id: str) -> DatasetGetEvaluationResponse
# fields: dataset_id, status, quality{grade_before, grade_after, score_before, score_after,
#         percentile_after, improvement_percent}, raw_results
```
- Read-only GET. `client.datasets.wait_for_evaluation(id)` polls until succeeded/failed/skipped.

## `client.autoscientist.create(...)` (resources/autoscientist.py)
```python
create(*, dataset_id: str,                         # required; must have finished processing
       model: str = omit,                          # e.g. "Qwen/Qwen3.5-2B" (list: autoscientist.list_models())
       training_method: "instruction" | "alignment" = omit,
       data_format: "chat" | "instruction" = omit,  # raw datasets only; DEFAULT IS "chat"
       column_mapping: {"prompt","completion","reasoning_trace","chosen","rejected"} = omit,
       hyperparams: {"training_type": "lora"|"full", "batch_size": "max"|int, n_epochs, learning_rate,
                     lora_r, lora_alpha, ...} = omit,
       max_iterations: float = omit,               # default 3
       target_win_rate: float = omit,              # 0.5–1; default 0.7 for small models
       augmentation_domain_rows=omit, augmentation_general_rows=omit,  # default 0, extra rows cost
       warm_start=omit, voucher=omit, alignment_dpo_fraction=omit,
       idempotency_key: str = omit) -> AutoscientistRun
```
- **There is NO `estimate` parameter** on `autoscientist.create`, and nothing else in the SDK prices a
  training run. `autoscientist.recommend_hyperparams(dataset_id=..., model=...)` returns the derived
  hyperparameters only, with no credits. So the "estimate first" rule cannot be met by the SDK for
  training: ask Adaption (dashboard/support) for the price, or accept an unquoted launch.
- `idempotency_key` is scoped to the dataset and only holds **while the run is in progress**. After a
  terminal state the same key starts a new run.
- Run fields: `id` (the run id), `status` (pending/running/succeeded/failed/cancelled),
  `iterations_completed`, `max_iterations`, `target_win_rate`, **`best_win_rate`**, `best_hyperparams`,
  `download_available`, `error`.

## Other AutoScientist calls
```python
client.autoscientist.get(experiment_id) -> AutoscientistRun
client.autoscientist.download(experiment_id) -> BinaryAPIResponse   # best model, application/gzip
client.autoscientist.cancel(experiment_id)
client.autoscientist.list_models()
client.autoscientist.wait_for_completion(...)
```

## Which calls spend credits
| Call | Spends credits | Estimate in the SDK |
|---|---|---|
| `datasets.invent` | yes | `estimate=True` → `estimated_credits` (no duration) |
| `datasets.upload_file(processing_mode="raw")` | not documented as charging | none |
| `datasets.get_evaluation`, `get`, `download` | no (reads) | — |
| `autoscientist.create` | yes (training) | **none** |

## Learned by running it (11 Dec 2026)

- **Model list** (`autoscientist.list_models()`, free): `Qwen/Qwen3.5-0.8B` is **not offered**.
  The smallest Qwen3.5 is `Qwen/Qwen3.5-2B` (LoRA or full, sft/dpo). We use 2B.
- **Raw upload renames columns.** After `upload_file(processing_mode="raw", column_mapping={"prompt": "prompt", "completion": "completion"})`
  the stored columns are `original_prompt` and `original_completion`. `autoscientist.create`
  therefore needs `column_mapping={"prompt": "original_prompt", "completion": "original_completion"}`;
  the plain names fail with HTTP 400 "Selected columns ... are not in this dataset" (no charge).
  A download of the probe dataset matched our 1,568 local rows exactly: raw mode did not rewrite labels.
- **Raw upload cost 0 credits** (balance 1,080.00 before and after, 1,568 rows).
- **Invent timing:** the 200-row pilot took about 1 hour from start to `succeeded`.
