"""Fine-tuned model endpoint on Modal: POST /extract {text} -> [{type, text}].

Loads the base model in ``HF_MODEL_ID`` (Qwen/Qwen3.5-2B) and, with ``MODAL_ADAPTER``, the
AutoScientist LoRA adapter from a Modal volume, merged once per container start. Runs on CPU or
(with ``MODAL_GPU``) a GPU and answers with the short JSON list the model was trained to write.
The API (shield/model.py) calls it through ``MODEL_URL`` and runs the exact-match guard and
validators on whatever comes back, so this file trusts the model only as far as parsing goes.

Deploy (full steps in deploy/README.md):

    HF_MODEL_ID=Qwen/Qwen3.5-2B MODAL_GPU=L4 MODAL_ADAPTER=v1 modal deploy deploy/modal_app.py

Privacy: the text is used for one generate call and never logged or stored.
"""

from __future__ import annotations

import os

import modal

# Overridable so a second copy (for example the base model, for evaluation) can run alongside.
APP_NAME = os.environ.get("MODAL_APP_NAME", "dpdp-shield-model")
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
# Empty = CPU (4 cores, about 0.4 s per generated token for the 2B model, measured 12 Dec).
# A GPU type such as "L4" makes replies fit the API's 8 s timeout, at a higher hourly price.
GPU = os.environ.get("MODAL_GPU", "").strip() or None
# The LoRA adapter from AutoScientist (ml/download_adapter.py), uploaded to the Modal volume
# below with `modal volume put`. Empty = serve HF_MODEL_ID as it is (the base model).
ADAPTER = os.environ.get("MODAL_ADAPTER", "").strip()
VOLUME_NAME = "dpdp-shield-adapters"
ADAPTER_ROOT = "/adapters"
# Hugging Face downloads are kept in a volume, so a cold start reads the base weights from Modal
# storage instead of downloading them again (the first container after a deploy fills it).
CACHE_VOLUME_NAME = "dpdp-shield-hf-cache"
CACHE_ROOT = "/cache"

# The CPU build uses PyTorch's small CPU-only wheel; a GPU build needs the default CUDA wheel.
_TORCH_INDEX = {} if GPU else {"extra_index_url": "https://download.pytorch.org/whl/cpu"}
# Not installed on purpose: flash-linear-attention (Triton kernels for Qwen3.5's linear-attention
# layers). Measured 12 Dec on an L4: 0.057 vs 0.060 s per token, while its first call compiles
# kernels for over 60 s. Per-token time here is dominated by generate()'s own overhead.
image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "torch==2.15.0",
        "transformers==5.27.1",
        "accelerate==1.16.0",
        "fastapi==0.167.0",
        "peft==0.22.0",
        **_TORCH_INDEX,
    )
    .env(
        {
            "HF_MODEL_ID": HF_MODEL_ID,
            "PROMPT_FORMAT": PROMPT_FORMAT,
            "MODAL_GPU": GPU or "",
            "MODAL_ADAPTER": ADAPTER,
            "HF_HOME": f"{CACHE_ROOT}/hf",
        }
    )
    # The same parser the API uses, so the endpoint returns only well-formed items.
    .add_local_python_source("shield")
)

app = modal.App(APP_NAME, image=image)
secrets = [modal.Secret.from_name(HF_SECRET_NAME)] if HF_SECRET_NAME else []
cache_volume = modal.Volume.from_name(CACHE_VOLUME_NAME, create_if_missing=True)
volumes = {CACHE_ROOT: cache_volume}
if ADAPTER:
    volumes[ADAPTER_ROOT] = modal.Volume.from_name(VOLUME_NAME, create_if_missing=True)


@app.cls(
    cpu=4.0,
    memory=8192,
    gpu=GPU,
    timeout=60,
    secrets=secrets,
    volumes=volumes,
    # Keep one container warm only during judging windows (costs credit):
    #   modal deploy with MIN_CONTAINERS=1 in the environment.
    min_containers=int(os.environ.get("MIN_CONTAINERS", "0")),
    # Bounds GPU spend if many requests arrive at once; extra ones wait or fall back to rules.
    max_containers=2,
    scaledown_window=300,
)
class Extractor:
    @modal.enter()
    def load(self) -> None:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        model_id = os.environ["HF_MODEL_ID"]
        token = os.environ.get("HF_TOKEN") or None
        on_gpu = bool(os.environ.get("MODAL_GPU"))
        # bfloat16 halves memory and is fast on GPUs; CPUs are safer in float32.
        dtype = torch.bfloat16 if on_gpu else torch.float32
        adapter = os.environ.get("MODAL_ADAPTER", "")
        if adapter:
            self.model, self.tokenizer = self._load_with_adapter(model_id, token, dtype, adapter)
        else:
            self.tokenizer = AutoTokenizer.from_pretrained(model_id, token=token)
            try:
                self.model = AutoModelForCausalLM.from_pretrained(
                    model_id, token=token, dtype=dtype
                )
            except (ValueError, KeyError):
                # Qwen3.5 checkpoints carry a vision part; some load only through this class.
                from transformers import AutoModelForImageTextToText

                self.model = AutoModelForImageTextToText.from_pretrained(
                    model_id, token=token, dtype=dtype
                )
        self.device = "cuda" if on_gpu else "cpu"
        self.model.to(self.device).eval()
        # Persist any newly downloaded weights so the next cold start skips the download.
        cache_volume.commit()
        torch.set_num_threads(4)

    @staticmethod
    def _load_with_adapter(model_id: str, token, dtype, adapter: str):
        """Base model + LoRA adapter, merged once at start-up so generation runs at base speed.

        AutoScientist trained the adapter on Qwen3_5ForConditionalGeneration (its weights are
        named model.language_model.layers.*), so the base is loaded through the same class:
        with the text-only class the LoRA would silently attach to nothing.
        """
        from peft import PeftModel
        from transformers import AutoModelForImageTextToText, AutoTokenizer

        path = f"{ADAPTER_ROOT}/{adapter}"
        base = AutoModelForImageTextToText.from_pretrained(model_id, token=token, dtype=dtype)
        model = PeftModel.from_pretrained(base, path)
        attached = sum(1 for name, _ in model.named_modules() if name.endswith("lora_A"))
        if attached == 0:
            raise RuntimeError(f"adapter {adapter!r} attached to no layers")
        print(f"adapter {adapter}: LoRA on {attached} modules, merging")  # no user text
        # The adapter ships the tokenizer and chat template it was trained with.
        return model.merge_and_unload(), AutoTokenizer.from_pretrained(path)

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

        inputs = self.tokenizer(self._prompt(text), return_tensors="pt").to(self.device)
        with torch.inference_mode():
            output = self.model.generate(
                **inputs,
                max_new_tokens=MAX_NEW_TOKENS,
                do_sample=False,  # temperature 0
                pad_token_id=self.tokenizer.pad_token_id or self.tokenizer.eos_token_id,
            )
        new_tokens = output[0][inputs["input_ids"].shape[1] :]
        return self.tokenizer.decode(new_tokens, skip_special_tokens=True)

    @modal.method()
    def debug(self, text: str) -> dict:
        """Raw model output, token count and timing, for tuning. Not exposed over HTTP; call it
        with modal.Cls.from_name(...)().debug.remote(text). Synthetic test text only."""
        import time

        start = time.perf_counter()
        raw = self.generate(text)
        seconds = time.perf_counter() - start
        return {"raw": raw, "new_tokens": len(self.tokenizer(raw)["input_ids"]), "seconds": seconds}

    @modal.asgi_app()
    def web(self):
        from fastapi import FastAPI
        from fastapi.responses import JSONResponse

        from shield.model import parse_items

        api = FastAPI(title="obscura-india model")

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
