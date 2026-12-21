"""Vision backends. All of them answer ask(image_path, prompt) -> str.

* ``llamacpp``     VisionPsy2 GGUF behind a local llama-server (OpenAI API). Fastest on a Mac.
* ``transformers`` VisionPsy2 safetensors via Hugging Face transformers (the reference setup).
* ``tesseract``    Classic OCR baseline, no VisionPsy2. Used to show what VisionPsy2 adds.

Everything runs on the local machine. Images are never uploaded anywhere.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import subprocess
import time
import urllib.request
from pathlib import Path

from . import prompts

DEFAULT_MODEL = os.environ.get("SNAPSWEEP_MODEL", "qvac/VisionPsy2-850M")


class Backend:
    name = "base"
    is_vlm = True
    model_version = ""

    def ask(self, image: str | Path, prompt: str, max_tokens: int = 384) -> str:
        raise NotImplementedError


class LlamaCppBackend(Backend):
    """Talks to `llama-server` started by scripts/serve_mac.sh (non-thinking mode)."""

    name = "llamacpp"

    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or os.environ.get("SNAPSWEEP_LLAMA_URL", "http://127.0.0.1:8080")).rstrip("/")
        if not self.base_url.startswith(("http://127.", "http://localhost", "http://[::1]")):
            raise ValueError("SnapSweep only talks to a model server on this machine (localhost).")
        try:
            with urllib.request.urlopen(self.base_url + "/v1/models", timeout=5) as r:
                data = json.load(r)
            self.model_version = data["data"][0]["id"]
        except Exception as e:  # noqa: BLE001
            raise RuntimeError(f"llama-server not reachable at {self.base_url} - run scripts/serve_mac.sh ({e})")

    def ask(self, image, prompt, max_tokens=384):
        mime = mimetypes.guess_type(str(image))[0] or "image/png"
        b64 = base64.b64encode(Path(image).read_bytes()).decode()
        body = {
            "model": self.model_version,
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},  # image first
                {"type": "text", "text": prompt},
            ]}],
            "max_tokens": max_tokens,
            "temperature": 0,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        req = urllib.request.Request(self.base_url + "/v1/chat/completions",
                                     data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)["choices"][0]["message"]["content"].strip()


class TransformersBackend(Backend):
    """Same calls as the official hf-inference/usage_inference.py example."""

    name = "transformers"

    def __init__(self, model_id: str = DEFAULT_MODEL):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        self.torch = torch
        if torch.cuda.is_available():
            dtype, device = torch.bfloat16, "cuda"
        elif torch.backends.mps.is_available():
            dtype, device = torch.float16, "mps"
        else:
            dtype, device = torch.float32, "cpu"
        self.processor = AutoProcessor.from_pretrained(model_id)
        self.model = AutoModelForImageTextToText.from_pretrained(model_id, dtype=dtype).to(device).eval()
        self.model_version = f"{model_id} ({device}, {str(dtype).replace('torch.', '')})"

    def ask(self, image, prompt, max_tokens=384):
        messages = [{"role": "user", "content": [
            {"type": "image", "url": str(Path(image).resolve())},  # image before the question
            {"type": "text", "text": prompt},
        ]}]
        inputs = self.processor.apply_chat_template(
            messages, add_generation_prompt=True, tokenize=True, return_dict=True,
            return_tensors="pt", enable_thinking=False,
        ).to(self.model.device)
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False)
        return self.processor.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()


class TesseractBaseline(Backend):
    """No VLM. It can only read text, so it answers the triage/count questions with 'UNKNOWN'."""

    name = "tesseract"
    is_vlm = False

    def __init__(self):
        out = subprocess.run(["tesseract", "--version"], capture_output=True, text=True)
        self.model_version = (out.stdout or out.stderr).splitlines()[0]

    def ask(self, image, prompt, max_tokens=384):
        if prompt != prompts.READ:
            return "UNKNOWN"
        out = subprocess.run(["tesseract", str(image), "-", "--psm", "3"], capture_output=True, text=True)
        return out.stdout.strip()


def get_backend(name: str, **kw) -> Backend:
    name = name.lower()
    if name in ("llamacpp", "llama", "gguf"):
        return LlamaCppBackend(kw.get("base_url"))
    if name in ("transformers", "hf"):
        return TransformersBackend(kw.get("model_id") or DEFAULT_MODEL)
    if name in ("tesseract", "baseline"):
        return TesseractBaseline()
    raise ValueError(f"unknown backend {name!r}")


class Timed:
    """Wrap a backend and record every call (prompt id, answer, seconds)."""

    def __init__(self, backend: Backend):
        self.b = backend
        self.calls: list[dict] = []

    def ask(self, image, prompt, max_tokens=384, tag=""):
        t = time.perf_counter()
        ans = self.b.ask(image, prompt, max_tokens)
        self.calls.append({"prompt": tag, "answer": ans, "seconds": round(time.perf_counter() - t, 2)})
        return ans
