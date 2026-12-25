"""The SnapSweep pipeline: ask VisionPsy2 -> check its answers -> decide -> act."""
from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import prompts
from .backends import Backend, Timed
from .detectors import Finding, scan_text, seedqr_to_text
from .imageprep import prepared

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".heic", ".tif", ".tiff"}
ORDER = {"CRITICAL": 3, "HIGH": 2, "REVIEW": 1, "CLEAN": 0}


@dataclass
class ScanResult:
    file: str
    verdict: str
    triage: str
    findings: list[dict]
    notes: list[str] = field(default_factory=list)
    seconds: float = 0.0
    calls: list[dict] = field(default_factory=list)   # raw model answers (only kept with keep_raw)
    qr_decoded: bool = False

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def iter_images(target: str | Path):
    p = Path(target)
    if p.is_file():
        yield p
        return
    for f in sorted(p.rglob("*")):
        if f.suffix.lower() in IMAGE_EXT and not any(part.startswith(".") for part in f.parts):
            yield f


def decode_qr(image: Path) -> str | None:
    """QR payloads are opaque to any reader model, so a classic decoder handles them."""
    try:
        import cv2
    except ImportError:
        return None
    img = cv2.imread(str(image))
    if img is None:
        return None
    data, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
    return data or None


def scan_image(image: Path, backend: Backend, keep_raw: bool = False) -> ScanResult:
    """Scan one photo. HEIC, rotated or very large photos are converted first (see imageprep)."""
    with prepared(image) as src:
        r = _scan(src, backend, keep_raw)
    r.file = str(image)
    return r


def _scan(image: Path, backend: Backend, keep_raw: bool) -> ScanResult:
    t0 = time.perf_counter()
    vlm = Timed(backend)
    notes: list[str] = []

    # 1. What kind of image is this?  (VisionPsy2 scene understanding)
    triage = prompts.parse_category(vlm.ask(image, prompts.TRIAGE, 16, tag="triage"))

    # 2. What exactly does it say?    (VisionPsy2 OCR)
    text = vlm.ask(image, prompts.READ, 512, tag="read")

    # 3. QR codes: decoded locally, then checked like any other text.
    qr = decode_qr(image)
    if qr:
        seed_text = seedqr_to_text(qr)
        text += "\n" + (seed_text or qr)
        notes.append("QR code decoded on-device" + (" (SeedQR format)" if seed_text else ""))

    # 4. Deterministic checks on what the model read.
    findings: list[Finding] = scan_text(text)
    kinds = {f.kind for f in findings}

    # 5. Cross-check: if a seed looks incomplete, ask the model how many words it can see.
    if "seed_fragment" in kinds or (triage == "SEED_PHRASE" and "seed_phrase" not in kinds):
        seen = prompts.parse_int(vlm.ask(image, prompts.COUNT, 8, tag="count"))
        if seen:
            notes.append(f"VisionPsy2 counts {seen} numbered words in the image")
        complete_wordlist = any(f.kind == "seed_fragment" and f.severity == "review" for f in findings)
        if triage == "SEED_PHRASE" and seen and 12 <= seen <= 24 and not complete_wordlist \
                and not any(f.severity in ("critical", "high") for f in findings):
            # Two independent model answers agree on a seed backup, even if the words are unreadable.
            findings.append(Finding("seed_suspected", "high",
                                    f"VisionPsy2 sees a recovery-phrase backup with {seen} words, "
                                    "but the words are not readable enough to verify", f"{seen} words"))

    # 6. Decide.
    verdict = "CLEAN"
    for f in findings:
        sev = {"critical": "CRITICAL", "high": "HIGH", "review": "REVIEW"}[f.severity]
        if ORDER[sev] > ORDER[verdict]:
            verdict = sev
    if verdict in ("CLEAN", "REVIEW") and triage in ("SEED_PHRASE", "PRIVATE_KEY", "API_KEY"):
        if verdict == "CLEAN":
            verdict = "REVIEW"
        notes.append(f"VisionPsy2 classifies this as {triage}, but no secret could be verified - check by hand")
    if triage == "QR_CODE" and not qr:
        verdict = max(verdict, "REVIEW", key=ORDER.get)
        notes.append("VisionPsy2 sees a QR code that could not be decoded")
    if triage == "NONE" and ORDER[verdict] >= ORDER["HIGH"]:
        notes.append("Checks overruled the model's label: it said NONE, but its own reading contains a likely secret")
    if triage == "NONE" and verdict == "REVIEW" and all(f.kind == "hex_key" for f in findings):
        notes.append("Model and context agree this is probably a public hash, not a key")

    return ScanResult(
        file=str(image), verdict=verdict, triage=triage,
        findings=[f.to_dict() for f in findings], notes=notes,
        seconds=round(time.perf_counter() - t0, 2),
        calls=vlm.calls if keep_raw else [{"prompt": c["prompt"], "seconds": c["seconds"]} for c in vlm.calls],
        qr_decoded=bool(qr),
    )


# --------------------------------------------------------------------------- #
# Actions
# --------------------------------------------------------------------------- #
def quarantine(result: ScanResult, vault: Path) -> Path:
    """Move a flagged image out of the gallery folder into a local quarantine folder."""
    vault.mkdir(parents=True, exist_ok=True)
    src = Path(result.file)
    dst = vault / src.name
    n = 1
    while dst.exists():
        dst = vault / f"{src.stem}_{n}{src.suffix}"
        n += 1
    shutil.move(str(src), dst)
    with (vault / "manifest.jsonl").open("a") as fh:
        fh.write(json.dumps({"from": str(src), "to": str(dst), "verdict": result.verdict,
                             "time": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
    return dst


def redacted_copy(result: ScanResult, out_dir: Path) -> Path:
    """Write a fully blurred copy (safe to keep in a synced gallery or to share)."""
    from PIL import Image, ImageDraw, ImageFilter

    out_dir.mkdir(parents=True, exist_ok=True)
    img = Image.open(result.file).convert("RGB")
    radius = max(12, min(img.size) // 25)
    img = img.filter(ImageFilter.GaussianBlur(radius))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, img.width, 34], fill=(200, 30, 50))
    d.text((10, 10), f"REDACTED BY SNAPSWEEP - {result.verdict}", fill="white")
    dst = out_dir / (Path(result.file).stem + "_redacted.jpg")
    img.save(dst, quality=88)
    return dst


# --------------------------------------------------------------------------- #
# Whole albums
# --------------------------------------------------------------------------- #
def scan_many(images, backend: Backend, workers: int = 1, cache=None, keep_raw: bool = False):
    """Yield (ScanResult, from_cache) for every image, `workers` model requests at a time.

    With a cache, photos already checked (same content hash, same model and
    pipeline version) come back instantly, and duplicates are scanned once.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed

    from .cache import file_hash

    pending: dict[str, list[Path]] = {}   # content hash -> files (duplicates share one scan)
    for img in images:
        digest = file_hash(img) if cache else str(img)
        hit = cache.get(digest) if cache else None
        if hit:
            yield _from_cache(img, hit), True
        else:
            pending.setdefault(digest, []).append(img)

    def work(digest):
        files = pending[digest]
        r = scan_image(files[0], backend, keep_raw)
        if cache:
            cache.put(digest, r.to_dict())
        return r, files[1:]

    def emit(r, dups):
        yield r, False
        for d in dups:  # identical copies of the same photo
            yield _from_cache(d, r.to_dict()), True

    if workers <= 1:
        for digest in pending:
            yield from emit(*work(digest))
        return
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(work, d) for d in pending]
        for fut in as_completed(futures):
            yield from emit(*fut.result())


def _from_cache(img, data: dict) -> ScanResult:
    fields = {k: v for k, v in data.items() if k in ScanResult.__dataclass_fields__ and k != "file"}
    return ScanResult(file=str(img), **fields)
