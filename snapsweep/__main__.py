"""SnapSweep command line.

    python -m snapsweep scan ~/Pictures/Screenshots --html report.html
    python -m snapsweep scan samples/images --backend tesseract        # OCR baseline, no VLM
    python -m snapsweep ui                                              # local web app
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .backends import get_backend
from .report import write_report
from .scanner import ORDER, iter_images, quarantine, redacted_copy, scan_image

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

    u = sub.add_parser("ui", help="start the local web app")
    u.add_argument("--port", type=int, default=8765)
    u.add_argument("--path", default="~/Pictures")

    a = ap.parse_args(argv)
    backend = get_backend(a.backend, model_id=a.model, base_url=a.url)

    if a.cmd == "ui":
        from .web import serve
        serve(backend, a.port, a.path)
        return 0

    results = []
    print(f"backend: {backend.name} · {backend.model_version}\n")
    for img in iter_images(a.target):
        r = scan_image(img, backend, keep_raw=a.keep_raw)
        results.append(r)
        c = COLORS[r.verdict]
        print(f"{c}{r.verdict:<8}\033[0m {img.name:<40} saw={r.triage:<12} {r.seconds:>5.1f}s")
        for f in r.findings:
            print(f"           - {f['detail']}  [{f['preview']}]")
            for fix in f.get("corrections", []):
                print(f"             ↳ {fix}")
        for n in r.notes:
            print(f"           · {n}")
        if ORDER[r.verdict] >= ORDER["HIGH"]:
            if a.redact:
                print(f"           → blurred copy: {redacted_copy(r, a.redact)}")
            if a.quarantine:
                print(f"           → moved to: {quarantine(r, a.quarantine)}")

    if a.json:
        a.json.write_text(json.dumps({"backend": backend.name, "model": backend.model_version,
                                      "results": [r.to_dict() for r in results]}, indent=2))
    if a.html:
        write_report([r.to_dict() for r in results], a.html, f"{backend.name} · {backend.model_version}")
        print(f"\nreport: {a.html}")
    flagged = sum(1 for r in results if r.verdict != "CLEAN")
    print(f"\n{len(results)} images · {flagged} flagged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
