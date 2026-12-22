"""Thumbnails and the static HTML report (same page as the live app, read-only)."""
from __future__ import annotations

import base64
import io
import json
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

UI = Path(__file__).parent / "ui.html"


def thumb(path: str | Path, blur: bool, size: int = 420) -> str:
    """Data-URL thumbnail. Flagged images are blurred so the report itself leaks nothing."""
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    im.thumbnail((size, size))
    if blur:
        im = im.filter(ImageFilter.GaussianBlur(max(6, size // 40)))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def page(config: dict) -> str:
    cfg = json.dumps(config).replace("</", "<\\/")
    return UI.read_text().replace("<script>\nconst CFG", f"<script>window.SNAPSWEEP={cfg};</script>\n<script>\nconst CFG", 1)


def write_report(results: list[dict], out: Path, model: str) -> Path:
    rows = []
    for r in results:
        r = dict(r)
        if Path(r["file"]).exists():
            r["thumb"] = thumb(r["file"], blur=r["verdict"] != "CLEAN")
        r["calls"] = [{"prompt": c["prompt"], "seconds": c["seconds"]} for c in r["calls"]]  # no raw text
        rows.append(r)
    out.write_text(page({"mode": "report", "model": model, "results": rows, "vlm": not model.startswith("tesseract")}))
    return out
