"""Fine-tuned model endpoint on Modal: POST /extract {text} -> [{type, text}].

Loads a merged (base + LoRA) model from the Hugging Face repo in ``HF_MODEL_ID`` with
transformers, on CPU, once per container start, and answers with the short JSON list the
model was trained to write. The API (shield/model.py) calls it through ``MODEL_URL`` and runs
the exact-match guard and validators on whatever comes back, so this file trusts the model
only as far as parsing goes.

Deploy (see deploy/README.md):

    HF_MODEL_ID=<user>/<merged-model-repo> modal deploy deploy/modal_app.py

Privacy: the text is used for one generate call and never logged or stored.
"""

from __future__ import annotations

import os

import modal

APP_NAME = "dpdp-shield-model"
# The exact prompt used for training (ml/build_data.py PROMPT_PREFIX).
PROMPT_PREFIX = "List the personal data in this text as JSON:\n"
MAX_NEW_TOKENS = 128
MAX_INPUT_CHARS = 4000  # same limit as /api/redact

# Read on the machine that runs `modal deploy` and baked into the image's environment.
HF_MODEL_ID = os.environ.get("HF_MODEL_ID", "")
# "chat" wraps the prompt in the tokenizer's chat template (thinking off); "raw" feeds the
# prompt as plain text. Use whichever matches how the adapter was trained.
PROMPT_FORMAT = os.environ.get("PROMPT_FORMAT", "chat")
# Name of a Modal secret holding HF_TOKEN, only needed for a private model repo.
HF_SECRET_NAME = os.environ.get("MODAL_HF_SECRET", "")

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "torch==2.15.0",
        "transformers==5.27.1",
        "accelerate==1.16.0",
        "fastapi==0.167.0",
        extra_index_url="https://download.pytorch.org/whl/cpu",
    )
    .env({"HF_MODEL_ID": HF_MODEL_ID, "PROMPT_FORMAT": PROMPT_FORMAT})
    # The same parser the API uses, so the endpoint returns only well-formed items.
    .add_local_python_source("shield")
)

app = modal.App(APP_NAME, image=image)
secrets = [modal.Secret.from_name(HF_SECRET_NAME)] if HF_SECRET_NAME else []


@app.cls(
    cpu=4.0,
    memory=8192,
    timeout=60,
    secrets=secrets,
    # Keep one container warm only during judging windows (costs credit):
    #   modal deploy with MIN_CONTAINERS=1 in the environment.
    min_containers=int(os.environ.get("MIN_CONTAINERS", "0")),
    scaledown_window=300,
)
class Extractor:
    @modal.enter()
    def load(self) -> None:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        model_id = os.environ["HF_MODEL_ID"]
        token = os.environ.get("HF_TOKEN") or None
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, token=token)
        try:
            self.model = AutoModelForCausalLM.from_pretrained(
                model_id, token=token, dtype=torch.float32
            )
        except (ValueError, KeyError):
            # Qwen3.5 checkpoints carry a vision part; some load only through this class.
            from transformers import AutoModelForImageTextToText

            self.model = AutoModelForImageTextToText.from_pretrained(
                model_id, token=token, dtype=torch.float32
            )
        self.model.eval()
        torch.set_num_threads(4)

    def _prompt(self, text: str) -> str:
        prompt = PROMPT_PREFIX + text
        if os.environ.get("PROMPT_FORMAT", "chat") == "raw":
            return prompt
        return self.tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,  # Qwen3.x: answer directly, no <think> block
        )

    def generate(self, text: str) -> str:
        import torch

        inputs = self.tokenizer(self._prompt(text), return_tensors="pt")
        with torch.inference_mode():
            output = self.model.generate(
                **inputs,
                max_new_tokens=MAX_NEW_TOKENS,
                do_sample=False,  # temperature 0
                pad_token_id=self.tokenizer.pad_token_id or self.tokenizer.eos_token_id,
            )
        new_tokens = output[0][inputs["input_ids"].shape[1] :]
        return self.tokenizer.decode(new_tokens, skip_special_tokens=True)

    @modal.asgi_app()
    def web(self):
        from fastapi import FastAPI
        from fastapi.responses import JSONResponse

        from shield.model import parse_items

        api = FastAPI(title="DPDP-Shield model")

        @api.get("/health")
        def health():
            return {"status": "ok", "model": os.environ.get("HF_MODEL_ID", "")}

        @api.post("/extract")
        def extract(body: dict):
            text = body.get("text") if isinstance(body, dict) else None
            if not isinstance(text, str) or len(text) > MAX_INPUT_CHARS:
                return JSONResponse(
                    status_code=422,
                    content={"error": {"code": "invalid_request", "message": "text: bad value"}},
                )
            if not text.strip():
                return []
            # parse_items drops anything that is not a {type, text} item; [] on bad JSON.
            return parse_items(self.generate(text))

        return api
