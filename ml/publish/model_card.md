---
license: apache-2.0
base_model: Qwen/Qwen3.5-2B
library_name: peft
language:
- en
- hi
tags:
- pii
- pii-detection
- india
- hinglish
- devanagari
- lora
- privacy
---

# DPDP-Shield v1: LoRA adapter for Indian PII extraction (Qwen3.5-2B)

A LoRA adapter (r=32, alpha=64, all attention and MLP projections) for
[Qwen/Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B) that **lists the Indian personal data
in a text** as a short JSON list. It is the model behind the DPDP-Shield playground, desktop app
and OpenAI-compatible gateway: https://github.com/devesh-narang/Hackathon-project (live demo: https://hackathon-project-r093.onrender.com)

```
Input : Mera aadhaar 2341 2341 2346 hai, naam रमेश कुमार, order 483917250263
Output: [{"type":"AADHAAR","text":"2341 2341 2346"},{"type":"NAME","text":"रमेश कुमार"}]
```

The order ID is a decoy (it even passes the Aadhaar checksum) and is not listed.
Labels: AADHAAR, PAN, PHONE, EMAIL, UPI, ACCOUNT, CARD, OTP, NAME, ADDRESS, DOB, CVV, EXPIRY.

## Intended use

Run it **next to rules, never alone, and never trust its output as is.** In DPDP-Shield:

1. Regex plus checksum validators find structured IDs.
2. The model lists what it found. Code keeps an item only if its `text` occurs **exactly** in
   the input and, for IDs, passes the same validators (Verhoeff, Luhn, PAN pattern). The model
   never rewrites the text, so it cannot change non-personal characters.
3. Rules win on structured IDs; the model decides names, addresses and dates of birth, and
   settles numbers the rules could not decide.

## How to use

```python
import torch
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoTokenizer

base = AutoModelForImageTextToText.from_pretrained("Qwen/Qwen3.5-2B", dtype=torch.bfloat16)
model = PeftModel.from_pretrained(base, "<this repo>").merge_and_unload().eval()
tok = AutoTokenizer.from_pretrained("<this repo>")

text = "Mera aadhaar 2341 2341 2346 hai, naam रमेश कुमार"
prompt = tok.apply_chat_template(
    [{"role": "user", "content": "List the personal data in this text as JSON:\n" + text}],
    tokenize=False,
    add_generation_prompt=True,
    enable_thinking=False,
)
inputs = tok(prompt, return_tensors="pt")
out = model.generate(**inputs, max_new_tokens=128, do_sample=False)
print(tok.decode(out[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True))
```

Greedy decoding (temperature 0) and `max_new_tokens=128`, as in the live endpoint
(`deploy/modal_app.py`). The adapter was trained against the same architecture published as
`Qwen/Qwen3.5-2B` (its config names a mirror, `togethercomputer/Qwen3.5-2B`).

## Training (Adaption AutoScientist)

- **Data:** the DPDP-Shield Hinglish PII training set, 12,979 synthetic rows built from 1,635
  templates written with Adaption Invent and filled locally with checksum-valid fakes.
  Uploaded raw so the labels were not rewritten.
- **Method:** AutoScientist, instruction format, LoRA, 3 iterations, about 105 minutes.
  Adaption's own judge gave a best win rate of 55.0% against the base model (this is
  Adaption's measure, not our accuracy).
- A v2 trained on 35,176 rows (with 2,793 harder templates) did **worse** on the test set below,
  so v1 is the one published and served.

## Evaluation

Frozen Hinglish PII benchmark: 300 texts, 698 planted values, 324 decoys, never used for
training. Numbers come only from the project's `ml/eval.py` (`data/results.json`).

| System | Left visible | Decoys hidden | Text intact | p50 latency |
|---|---|---|---|---|
| Rules + this adapter (L4 GPU, HTTP) | 2.4% | 9.6% | 98.5% | 2.9 s |
| This adapter alone | 6.5% | 1.5% | 99.8% | 2.9 s |
| Qwen3.5-2B, not fine-tuned | 100% | 0% | 100% | 6.1 s |
| Rules only | 42.5% | 8.0% | 98.7% | <1 ms |
| OpenAI privacy filter (CPU) | 12.0% | 88.3% | 80.9% | 231 ms |
| Presidio + India recognizers (CPU) | 33.8% | 54.9% | 80.2% | 9 ms |

With the rules, the values left visible per label: NAME 6.3%, PHONE 2.6%, ADDRESS 1.9%,
EXPIRY 6.7%; every other label 0%.

## Limitations

- It is slow on CPU; DPDP-Shield serves it on a GPU and falls back to the rules after 8 s.
- It misses some names (6.3% with the rules) and stops some addresses early.
- Hindi is the only Indic language covered; numbers written in words are not handled.
- Trained only on synthetic, LLM-written text, which is cleaner than real tickets and logs.
- It is a detection aid, not a compliance tool. Do not rely on it as the only safeguard.
