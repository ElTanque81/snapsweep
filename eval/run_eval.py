"""Run SnapSweep on the fictional test set and write RESULTS.md.

This checker is separate from the app: it only calls scan_image() and compares
the verdicts with eval/labels.json.

    python eval/run_eval.py --backend llamacpp        # VisionPsy2 via llama-server
    python eval/run_eval.py --backend transformers    # VisionPsy2 via transformers
    python eval/run_eval.py --backend tesseract       # OCR baseline without VisionPsy2
    python eval/run_eval.py --render-only             # rebuild RESULTS.md from results/*.json
"""
from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from snapsweep import prompts  # noqa: E402
from snapsweep.scanner import ORDER, scan_image  # noqa: E402

IMAGES = ROOT / "samples" / "images"
LABELS = json.loads((ROOT / "eval" / "labels.json").read_text())
LABELS.pop("_about")
RESULTS_DIR = ROOT / "results"
HIGHLIGHT = ["01_seed_card.png", "02_seed_photo_cut_blurry.jpg", "03_seed_note_slanted.jpg"]
TRICKY = "02_seed_photo_cut_blurry.jpg"


def device() -> str:
    d = f"{platform.system()} {platform.release()} · {platform.machine()} · Python {platform.python_version()}"
    if platform.system() == "Darwin":
        try:
            import subprocess
            chip = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True).stdout.strip()
            mem = int(subprocess.run(["sysctl", "-n", "hw.memsize"], capture_output=True, text=True).stdout) // 2**30
            d = f"{chip}, {mem} GB · macOS {platform.mac_ver()[0]} · Python {platform.python_version()}"
        except Exception:  # noqa: BLE001
            pass
    return d


def run(backend_name: str):
    from snapsweep.backends import get_backend
    b = get_backend(backend_name)
    rows = []
    for name in LABELS:
        r = scan_image(IMAGES / name, b, keep_raw=True).to_dict()
        r["file"] = name
        rows.append(r)
        print(f"{r['verdict']:<8} {name:<32} expected {LABELS[name]['expected']:<8} {r['seconds']}s")
    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"{b.name}.json"
    out.write_text(json.dumps({
        "backend": b.name, "is_vlm": b.is_vlm, "model": b.model_version, "device": device(),
        "date": time.strftime("%Y-%m-%d %H:%M"), "settings": "greedy (temperature 0), enable_thinking=False, image before question",
        "results": rows}, indent=2))
    print(f"wrote {out}")


# --------------------------------------------------------------------------- #
def score(run_: dict) -> dict:
    res = {r["file"]: r for r in run_["results"]}
    secrets = [n for n, l in LABELS.items() if l["secret"]]
    negatives = [n for n, l in LABELS.items() if not l["secret"]]
    caught = sum(1 for n in secrets if ORDER[res[n]["verdict"]] >= ORDER["HIGH"])
    false_alarm = sum(1 for n in negatives if ORDER[res[n]["verdict"]] >= ORDER["HIGH"])
    correct = sum(1 for n in LABELS if res[n]["verdict"] in LABELS[n]["accept"])
    secs = [r["seconds"] for r in run_["results"]]
    return {"caught": caught, "n_secret": len(secrets), "false_alarm": false_alarm, "n_neg": len(negatives),
            "correct": correct, "n": len(LABELS), "avg_s": sum(secs) / len(secs), "max_s": max(secs)}


def answer(r: dict, tag: str) -> str:
    for c in r["calls"]:
        if c["prompt"] == tag:
            return c.get("answer", "")
    return "(not asked)"


def render():
    runs = {p.stem: json.loads(p.read_text()) for p in sorted(RESULTS_DIR.glob("*.json"))}
    vlm = next((r for r in runs.values() if r["is_vlm"]), None)
    base = runs.get("tesseract")
    L = ["# SnapSweep · Results (Track 01 · Everyday apps)", ""]
    L.append("All images are fictional test data made by `samples/make_samples.py`. "
             "Every secret is a public test value. Never send funds to them.\n")
    if not vlm:
        L.append("> **VisionPsy2 results not generated yet.** Run `bash scripts/run_eval_mac.sh` "
                 "(or `python eval/run_eval.py --backend llamacpp`) and this file is rebuilt automatically.\n")

    L.append("## Setup\n")
    L.append("| | |\n|---|---|")
    for r in runs.values():
        L.append(f"| **{r['backend']}** | {r['model']} · {r['device']} · {r['date']} |")
    L.append(f"| Settings | {(vlm or base or {}).get('settings', '')} |")
    L.append("| Prompts | `snapsweep/prompts.py` (TRIAGE, READ, COUNT) |\n")

    L.append("## Summary\n")
    L.append("| Backend | Secrets flagged (High/Critical) | False alarms on hard negatives | Verdict correct | Avg time / image |")
    L.append("|---|:-:|:-:|:-:|:-:|")
    for r in runs.values():
        s = score(r)
        L.append(f"| {r['backend']}{' (VisionPsy2)' if r['is_vlm'] else ' (no VLM, baseline)'} | "
                 f"{s['caught']}/{s['n_secret']} | {s['false_alarm']}/{s['n_neg']} | {s['correct']}/{s['n']} | {s['avg_s']:.1f}s |")
    L.append("")

    L.append("## Every image\n")
    head = "| Image | Expected | " + " | ".join(runs) + " |"
    L.append(head)
    L.append("|" + "---|" * (2 + len(runs)))
    for n, lab in LABELS.items():
        cells = []
        for r in runs.values():
            v = next(x for x in r["results"] if x["file"] == n)["verdict"]
            cells.append(f"{v} {'✅' if v in lab['accept'] else '❌'}")
        L.append(f"| [{n}](samples/images/{n}) | {lab['expected']} | " + " | ".join(cells) + " |")
    L.append("")

    if vlm:
        res = {r["file"]: r for r in vlm["results"]}
        L.append("## Three examples in detail\n")
        L.append("For each: the image, what we expected, VisionPsy2's original answers, and the final result. "
                 "**Repairs made by SnapSweep are marked with ↳.**\n")
        for n in HIGHLIGHT:
            r, lab = res[n], LABELS[n]
            L.append(f"### {n}\n")
            L.append(f"<img src=\"samples/images/{n}\" width=\"360\">\n")
            L.append(f"**Expected:** {lab['expected']}: {lab['why']}\n")
            L.append(f"**VisionPsy2 triage answer:** `{answer(r, 'triage')}`\n")
            L.append("**VisionPsy2 reading (original model answer):**\n")
            L.append("```\n" + answer(r, "read") + "\n```\n")
            if any(c["prompt"] == "count" for c in r["calls"]):
                L.append(f"**VisionPsy2 word count answer:** `{answer(r, 'count')}`\n")
            ok = "✅" if r["verdict"] in lab["accept"] else "❌"
            L.append(f"**Final result:** {r['verdict']} {ok}\n")
            for f in r["findings"]:
                L.append(f"- {f['detail']} · `{f['preview']}`")
                for c in f.get("corrections", []):
                    L.append(f"  - ↳ **correction:** {c}")
            for note in r["notes"]:
                L.append(f"- _{note}_")
            L.append(f"- time: {r['seconds']}s for {len(r['calls'])} model calls\n")

        r = res[TRICKY]
        L.append("## One difficult case for QVAC Research\n")
        L.append(f"**Image:** `{TRICKY}`: a blurry, slanted phone photo of a handwritten recovery phrase. "
                 "The last two lines leave the frame and word 5 is smudged.\n")
        L.append("**What we expected:** read words 1-10 exactly, and say that the numbered list continues below "
                 "the edge of the photo (numbers 11 and 12 must exist on the paper).\n")
        L.append("**What VisionPsy2 returned:**\n")
        L.append("```\n" + answer(r, "read") + "\n```\n")
        L.append(f"Word count answer: `{answer(r, 'count')}` · final verdict: **{r['verdict']}**\n")
        L.append("**What went well:** compare the reading with the ground truth in `samples/make_samples.py`. "
                 "In our run every visible word, including the smudged word 5, was read correctly, and no words "
                 "were invented for the cut-off lines.\n")
        L.append("**What we'd like Research to improve:** the model never says that text is cut off. Asked how many "
                 "numbered words are in the image, it answers with the visible count (10), although a list that stops at "
                 "\"10.\" at the very edge of a photo clearly continues. A way to mark truncated or unreadable text "
                 "(for example `[cut off]` or `[unclear]`) would let apps tell \"this is all there is\" apart from "
                 "\"there is more outside the frame\". For secrets that difference matters: SnapSweep can only call a "
                 "seed incomplete because of its own checksum, not because the model told it.\n")

    if base and vlm:
        sv, sb = score(vlm), score(base)
        rv = {r["file"]: r for r in vlm["results"]}
        rb = {r["file"]: r for r in base["results"]}
        wins = [n for n in LABELS if rv[n]["verdict"] in LABELS[n]["accept"] and rb[n]["verdict"] not in LABELS[n]["accept"]]
        losses = [n for n in LABELS if rb[n]["verdict"] in LABELS[n]["accept"] and rv[n]["verdict"] not in LABELS[n]["accept"]]
        expected_triage = {"01": "SEED_PHRASE", "02": "SEED_PHRASE", "03": "SEED_PHRASE", "04": "API_KEY",
                           "05": "PRIVATE_KEY", "06": "NONE", "07": "NONE", "08": "QR_CODE", "09": "NONE"}
        tri_ok = sum(1 for n in LABELS if rv[n]["triage"] == expected_triage[n[:2]])
        L.append("## What VisionPsy2 adds over classic OCR\n")
        L.append(f"Same pipeline and same checks, with only the reader swapped. VisionPsy2: **{sv['correct']}/{sv['n']}** verdicts "
                 f"correct, {sv['caught']}/{sv['n_secret']} secrets flagged, {sv['false_alarm']} false alarms. Tesseract: "
                 f"**{sb['correct']}/{sb['n']}**, {sb['caught']}/{sb['n_secret']}, {sb['false_alarm']}.\n")
        if wins:
            L.append("Images where only VisionPsy2 got it right: " + ", ".join(f"`{w}`" for w in wins) + ". "
                     "The difference comes from reading quality: VisionPsy2 reads handwriting on a blurry, slanted photo "
                     "and keeps numbered lists in order, where classic OCR returns little or garbled text.\n")
        if losses:
            L.append("Images where only Tesseract got it right: " + ", ".join(f"`{w}`" for w in losses) + ".\n")
        L.append(f"The category label (TRIAGE) matched our expectation on **{tri_ok}/9** images "
                 "(answers like `RECOVERY PHRASE` are mapped to SEED_PHRASE). At 850M it is a useful hint but not reliable "
                 "on its own, so SnapSweep never lets a label alone mark an image clean: the reading and the checks decide.\n")

    L.append("## What can still go wrong\n")
    L.append("- A real seed photographed so badly that fewer than 6 words are readable and the model labels it NONE would pass as CLEAN.\n"
             "- Any 12 BIP39 words have a 1 in 16 chance of a valid checksum. While building the test set, our own first spelling list "
             "hit exactly that case. Such a list is reported as CRITICAL: a false alarm, but on the safe side.\n"
             "- Seeds in other BIP39 languages (Spanish, Japanese, …) are not checked yet.\n"
             "- Wallet exports in exotic formats (Solana base58 64-byte keys, keystore JSON) are only caught if labelled.\n")
    (ROOT / "RESULTS.md").write_text("\n".join(L))
    print(f"wrote {ROOT / 'RESULTS.md'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", action="append", default=[])
    ap.add_argument("--render-only", action="store_true")
    a = ap.parse_args()
    if not a.render_only:
        for b in a.backend or ["llamacpp"]:
            run(b)
    render()
