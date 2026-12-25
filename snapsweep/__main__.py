"""SnapSweep command line.

    python -m snapsweep scan ~/Pictures/Screenshots --html report.html
    python -m snapsweep scan samples/images --backend tesseract        # OCR baseline, no VLM
    python -m snapsweep ui                                              # local web app
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .backends import get_backend
from .report import write_report
from .cache import ResultCache
from .scanner import ORDER, iter_images, quarantine, redacted_copy, scan_many

COLORS = {"CRITICAL": "\033[91m", "HIGH": "\033[93m", "REVIEW": "\033[33m", "CLEAN": "\033[92m"}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="snapsweep", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--backend", default="llamacpp", help="llamacpp (default) | transformers | tesseract")
    ap.add_argument("--model", default=None, help="transformers: Hub id or local folder (default qvac/VisionPsy2-850M)")
    ap.add_argument("--url", default=None, help="llamacpp: server URL (default http://127.0.0.1:8080)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="scan an image or a folder")
    s.add_argument("target")
    s.add_argument("--json", type=Path, help="write results as JSON")
    s.add_argument("--html", type=Path, help="write an HTML report (flagged thumbnails are blurred)")
    s.add_argument("--quarantine", type=Path, help="move CRITICAL/HIGH images into this folder")
    s.add_argument("--redact", type=Path, help="write blurred copies of flagged images into this folder")
    s.add_argument("--keep-raw", action="store_true",
                   help="store the model's raw answers in the JSON (test data only - may contain secrets)")
    s.add_argument("--workers", type=int, default=None,
                   help="model requests in parallel (default 2 for llamacpp, 1 otherwise; match scripts/serve.sh SLOTS)")
    s.add_argument("--no-cache", action="store_true", help="ignore and do not update the result cache")
    s.add_argument("--quiet", action="store_true",
                   help="print no file names, only progress and totals (safe to share)")

    u = sub.add_parser("ui", help="start the local web app")
    u.add_argument("--port", type=int, default=8765)
    u.add_argument("--path", default="~/Pictures")

    a = ap.parse_args(argv)
    backend = get_backend(a.backend, model_id=a.model, base_url=a.url)

    if a.cmd == "ui":
        from .web import serve
        serve(backend, a.port, a.path)
        return 0

    images = list(iter_images(a.target))
    workers = a.workers or (2 if backend.name == "llamacpp" else 1)
    cache = None if a.no_cache else ResultCache(Path.home() / ".snapsweep" / "cache.sqlite",
                                                f"{backend.name}:{backend.model_version}")
    print(f"backend: {backend.name} · {backend.model_version} · {len(images)} images · {workers} worker(s)"
          f"{'' if cache else ' · no cache'}\n")

    results, n_cached, t0 = [], 0, time.perf_counter()
    for r, cached in scan_many(images, backend, workers, cache, a.keep_raw):
        results.append(r)
        n_cached += cached
        done, fresh = len(results), len(results) - n_cached
        elapsed = time.perf_counter() - t0
        eta = (elapsed / fresh) * (len(images) - done) if fresh else 0
        if a.quiet:
            if r.verdict != "CLEAN" or done == len(images) or done % 25 == 0:
                print(f"\r{done}/{len(images)} · {sum(x.verdict != 'CLEAN' for x in results)} flagged · "
                      f"~{eta / 60:.0f} min left   ", end="", flush=True)
        else:
            c = COLORS[r.verdict]
            name = Path(r.file).name
            tag = "cached" if cached else f"{r.seconds:>5.1f}s"
            print(f"{c}{r.verdict:<8}\033[0m {name:<40} saw={r.triage:<12} {tag:>6}   [{done}/{len(images)}, ~{eta / 60:.0f} min left]")
            for f in r.findings:
                print(f"           - {f['detail']}  [{f['preview']}]")
                for fix in f.get("corrections", []):
                    print(f"             ↳ {fix}")
            for n in r.notes:
                print(f"           · {n}")
        if ORDER[r.verdict] >= ORDER["HIGH"]:
            if a.redact:
                dst = redacted_copy(r, a.redact)
                a.quiet or print(f"           → blurred copy: {dst}")
            if a.quarantine:
                dst = quarantine(r, a.quarantine)
                a.quiet or print(f"           → moved to: {dst}")
    elapsed = time.perf_counter() - t0
    results.sort(key=lambda r: r.file)

    if a.json:
        a.json.write_text(json.dumps({"backend": backend.name, "model": backend.model_version,
                                      "results": [r.to_dict() for r in results]}, indent=2))
    if a.html:
        write_report([r.to_dict() for r in results], a.html, f"{backend.name} · {backend.model_version}")
        print(f"\nreport: {a.html}")
    counts = {v: sum(1 for r in results if r.verdict == v) for v in ORDER}
    fresh = len(results) - n_cached
    rate = fresh / elapsed * 60 if fresh and elapsed else 0
    print(f"\n\n{len(results)} images in {elapsed:.0f}s · {fresh} analysed, {n_cached} from cache"
          + (f" · {rate:.0f} images/min" if rate else ""))
    print(" · ".join(f"{v} {n}" for v, n in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
