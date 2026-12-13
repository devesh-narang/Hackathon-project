"""EXPERIMENT, NOT LIVE. The fine-tuned model served with vLLM (same API as deploy/modal_app.py).

Status 12 Dec: 3.5x faster per request and identical output on spot checks, but on a full pass
over the test set it hung for 60 s on 29 of the first 160 texts (most likely Triton re-tuning
Qwen3.5's linear-attention kernels for each new input length), and cold starts take 90-200 s.
The live endpoint stays on deploy/modal_app.py. Details and next steps: PROBLEMS.md item 5.
Do not deploy this under the live app name until those hangs are fixed and measured.


POST /extract {text} -> [{type, text}]   and   GET /health

Why a second file: deploy/modal_app.py runs the model with plain ``transformers``, which on
Qwen3.5 spends most of each request on per-token Python and kernel-launch overhead (about
57 ms per generated token on an L4, so ~3 s for a typical answer). vLLM runs the same weights
with CUDA graphs and fused kernels. Measured 12 Dec on an L4, four synthetic texts, identical
output: 0.65-1.0 s per request instead of 2.3-3.5 s. The price is a slower cold start, about
90 s instead of 25 s (PROBLEMS.md item 5).

The weights are the v1 LoRA merged into Qwen/Qwen3.5-2B once, ahead of time, and stored in the
``dpdp-shield-adapters`` volume at ``/v1-merged`` (``modal run deploy/modal_vllm.py::merge``),
so start-up does not need PEFT and vLLM needs no LoRA support for Qwen3.5's linear-attention
layers. Greedy decoding, the training prompt in the chat template with thinking off, and
``max_tokens=128``, exactly as in modal_app.py.

It deploys under the same app and class name as modal_app.py, so the URL stays
``https://<workspace>--dpdp-shield-model-extractor-web.us-east.modal.run`` and Render's
``MODEL_URL`` does not change. Deploying either file replaces the other:

    modal run deploy/modal_vllm.py::merge         # once, writes /v1-merged
    modal deploy deploy/modal_vllm.py             # serve with vLLM
    MODAL_GPU=L4 MODAL_ADAPTER=v1 HF_MODEL_ID=Qwen/Qwen3.5-2B modal deploy deploy/modal_app.py
                                                  # back to transformers

Privacy: the text is used for one generate call and never logged or stored.
"""

from __future__ import annotations

import os

import modal

APP_NAME = os.environ.get("MODAL_APP_NAME", "dpdp-shield-model")
BASE_MODEL = "Qwen/Qwen3.5-2B"
MERGED_DIR = "/adapters/v1-merged"
PROMPT_PREFIX = "List the personal data in this text as JSON:\n"  # ml/build_data.py
MAX_NEW_TOKENS = 128
MAX_INPUT_CHARS = 4000  # same limit as /api/redact
GPU = os.environ.get("MODAL_GPU", "L4")

vllm_image = (
    modal.Image.debian_slim(python_version="3.12")
    # FastAPI comes with vLLM. Resolved 12 Dec: vllm 0.35.0 brings torch 2.14.0 (CUDA 13.0).
    .pip_install("vllm==0.35.0", "pillow==13.0.0")
    # Qwen3.5 is a vision-language model and vLLM loads its image processor even with images
    # switched off, which needs torchvision. Installed without deps so pip cannot swap torch.
    .run_commands(
        "pip install --no-deps torchvision==0.29.2 "
        "--extra-index-url https://download.pytorch.org/whl/cu130"
    )
    .env(
        {
            "HF_HOME": "/cache/hf",
            # Kernel caches on the volume. Without them every cold start recompiles Qwen3.5's
            # linear-attention (GDN) Triton kernels: measured 12 Dec, start-up 198 s -> 91 s.
            "VLLM_CACHE_ROOT": "/cache/vllm",
            "TRITON_CACHE_DIR": "/cache/triton",
        }
    )
    .add_local_python_source("shield")
)
merge_image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install("torch==2.15.0", "transformers==5.27.1", "accelerate==1.16.0", "peft==0.22.0")
    .env({"HF_HOME": "/cache/hf"})
)

app = modal.App(APP_NAME)
cache_volume = modal.Volume.from_name("dpdp-shield-hf-cache", create_if_missing=True)
adapters_volume = modal.Volume.from_name("dpdp-shield-adapters", create_if_missing=True)
volumes = {"/cache": cache_volume, "/adapters": adapters_volume}


@app.function(image=merge_image, gpu=GPU, volumes=volumes, timeout=1200)
def merge(adapter: str = "v1") -> list[str]:
    """Merge the LoRA adapter into the base weights and save them to /adapters/<adapter>-merged."""
    import shutil

    import torch
    from peft import PeftModel
    from transformers import AutoModelForImageTextToText

    out = f"/adapters/{adapter}-merged"
    base = AutoModelForImageTextToText.from_pretrained(BASE_MODEL, dtype=torch.bfloat16)
    model = PeftModel.from_pretrained(base, f"/adapters/{adapter}").merge_and_unload()
    model.save_pretrained(out, safe_serialization=True)
    # The tokenizer, chat template and processor files the adapter was trained with.
    for name in (
        "tokenizer.json",
        "tokenizer_config.json",
        "chat_template.jinja",
        "special_tokens_map.json",
        "preprocessor_config.json",
        "processor_config.json",
    ):
        if os.path.exists(f"/adapters/{adapter}/{name}"):
            shutil.copy(f"/adapters/{adapter}/{name}", f"{out}/{name}")
    adapters_volume.commit()
    return sorted(os.listdir(out))


@app.cls(
    image=vllm_image,
    gpu=GPU,
    volumes=volumes,
    timeout=60,  # per request
    # vLLM start-up (load, profile, CUDA graphs) takes 90-200 s; the default would kill it.
    startup_timeout=600,
    # deploy/keep_warm.py raises this to 1 during the judging window.
    min_containers=int(os.environ.get("MIN_CONTAINERS", "0")),
    max_containers=2,  # bounds GPU spend if many requests arrive at once
    scaledown_window=300,
)
class Extractor:
    @modal.enter()
    def load(self) -> None:
        from vllm import LLM, SamplingParams

        self.llm = LLM(
            model=MERGED_DIR,
            dtype="bfloat16",
            max_model_len=4096,  # 4,000 characters of input fit well inside this
            gpu_memory_utilization=0.85,
            limit_mm_per_prompt={"image": 0, "video": 0},  # text only
            # One request at a time is the normal load; small limits keep start-up profiling short.
            max_num_seqs=8,
            max_num_batched_tokens=4096,
        )
        # Keep newly compiled kernels for the next cold start.
        cache_volume.commit()
        self.tokenizer = self.llm.get_tokenizer()
        self.params = SamplingParams(temperature=0, max_tokens=MAX_NEW_TOKENS)

    def generate(self, text: str) -> str:
        prompt = self.tokenizer.apply_chat_template(
            [{"role": "user", "content": PROMPT_PREFIX + text}],
            tokenize=False,
            add_generation_prompt=True,
            enable_thinking=False,  # Qwen3.x: answer directly, no <think> block
        )
        return self.llm.generate([prompt], self.params, use_tqdm=False)[0].outputs[0].text

    @modal.method()
    def debug(self, text: str) -> dict:
        """Raw output, token count and timing for tuning (synthetic text only). Not over HTTP."""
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

        api = FastAPI(title="obscura-india model (vLLM)")

        @api.get("/health")
        def health():
            return {"status": "ok", "model": BASE_MODEL + " + v1 LoRA (merged)", "engine": "vllm"}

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
