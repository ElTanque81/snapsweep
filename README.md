# SnapSweep 🔍🖼️

**Finds seed phrases, private keys and API keys hiding in your photos and screenshots, 100% on your own device.**

Built for the [VisionPsy Hackathon](https://dorahacks.io/hackathon/visionpsy/detail) · Track 01 · Everyday apps · powered by **QVAC VisionPsy2-850M**

▶️ **Demo video (2 min):** https://youtu.be/z8B5pcVxIL8

---

## Who it helps

Everyone who owns crypto, and everyone who has ever taken a screenshot of something they shouldn't have.

People photograph their 12-word recovery phrase "just for a minute". They screenshot the API key an exchange shows only once, or the wallet's *Export private key* screen. Those pictures then sit in the camera roll for years and get synced to the cloud with everything else. Secret scanners only look at text files, so a seed phrase inside a JPEG is invisible to them.

SnapSweep looks at the pictures themselves. Because the pictures contain the most sensitive data a person owns, **uploading them to a cloud AI is not an option**. That is exactly what an on-device vision model like VisionPsy2 makes possible.

## What it does

```
 photo / screenshot
        │
        ▼
 ① VisionPsy2: TRIAGE  "What kind of image is this?"  → SEED_PHRASE | PRIVATE_KEY | API_KEY | QR_CODE | NONE
 ② VisionPsy2: READ    "Read all text exactly"        → transcription
        │                                   (QR codes are decoded on-device with OpenCV)
        ▼
 ③ Deterministic checks on what the model read
      • BIP39 words  → repair misreads (BIP39 words are unique by their first 4 letters)
                     → validate the SHA-256 checksum
      • WIF / xprv   → base58check
      • 64-hex keys  → only critical if the screen says "private key" (a tx hash looks the same)
      • API keys     → provider patterns + "Secret Key: …" labels
 ④ VisionPsy2: COUNT   "How many numbered words do you see?"   (only if a seed looks incomplete)
        │
        ▼
 ⑤ Decision: CRITICAL · HIGH · REVIEW · CLEAN
 ⑥ Action:   move to a quarantine folder · save a blurred copy · HTML report
```

VisionPsy2 does the seeing; plain, testable Python decides. The model and the checks correct each other:

- **The model rescues the checks.** On a blurry, cut-off photo where no checksum can pass, the triage label (`SEED_PHRASE`) and the word count keep the image from being marked clean.
- **The checks correct the model.** A misread word (`spoll` → `spoil`) is repaired by prefix and confirmed by the checksum. A 64-hex string the model reads perfectly is still not called a private key unless the screen says so.

Secrets are **never shown in full**: reports show the type, length and at most the first 2 characters. Repairs are described by word position only. Flagged thumbnails are blurred (in the app you hold the mouse button on a card to peek).

## Quick start (macOS)

```bash
git clone https://github.com/ElTanque81/snapsweep.git && cd snapsweep
bash scripts/setup_mac.sh       # venv, llama.cpp + tesseract via Homebrew, VisionPsy2-850M GGUF (~0.6 GB), test images
bash scripts/run_eval_mac.sh    # runs the test set with VisionPsy2 and the OCR baseline → RESULTS.md, report.html
bash scripts/demo.sh            # starts the app at http://127.0.0.1:8765
```

Linux: install `llama.cpp` (build b11938 or newer) and `tesseract` with your package manager, then run the same scripts.

### Command line

```bash
source .venv/bin/activate
bash scripts/serve.sh &                                    # VisionPsy2 on 127.0.0.1:8080
python -m snapsweep scan ~/Pictures/Screenshots --html report.html
python -m snapsweep scan ~/Pictures --quarantine ~/SnapSweepVault --redact ~/SnapSweepRedacted
python -m snapsweep ui --path ~/Pictures                   # the app
python -m snapsweep --backend tesseract scan samples/images   # baseline without VisionPsy2
```

### Scanning a whole album

On the test set VisionPsy2 needs about 2.7 s per image on an Apple M4, so a first full scan of 1,000 photos takes roughly 25-45 minutes, depending on how much the parallel slots help. SnapSweep is built so you pay that only once:

- **Result cache.** Every photo is identified by its SHA-256 content hash. Photos already checked (same model, same pipeline version) come back instantly, duplicates are scanned once, and an interrupted scan resumes where it stopped. The cache (`~/.snapsweep/cache.sqlite`) stores verdicts and masked findings only, never what the model read.
- **Two requests in parallel.** `scripts/serve.sh` starts llama-server with 2 slots (`SLOTS=...` to change) and the CLI and app keep 2 images in flight.
- **Phone photos made cheap.** HEIC is converted, EXIF rotation applied, and the long side capped at 1920 px before the model sees it (`SNAPSWEEP_MAX_SIDE`). A 12 MP photo would otherwise cost far more image tokens than a screenshot.
- **Progress and ETA**, and `--quiet` prints only counts, so you can share a benchmark of your own album without revealing file names.

```bash
python -m snapsweep scan ~/Pictures --quiet          # first run: full scan
python -m snapsweep scan ~/Pictures --quiet          # later runs: only new photos
```

### Reference path: Hugging Face transformers

```bash
pip install -r requirements-transformers.txt
python -m snapsweep --backend transformers scan samples/images        # loads qvac/VisionPsy2-850M
python eval/run_eval.py --backend transformers
```

## Results

See **[RESULTS.md](RESULTS.md)**. It is generated by `eval/run_eval.py`, which is kept separate from the app and only compares verdicts with `eval/labels.json`.

The test set (`samples/images`, made by `samples/make_samples.py`, all fictional) has 9 images:

| # | Image | Why it is there |
|---|---|---|
| 01 | Printed recovery card, two columns | read order must be fixed by the word numbers |
| 02 | **Blurry, slanted phone photo, last lines cut off, one word smudged** | the hard case: no checksum can pass, must still be flagged |
| 03 | Handwritten note, slanted, one word smudged | repair + checksum |
| 04 | Exchange "API key created" screen | API key + secret key |
| 05 | Wallet "Export private key" screen | 64-hex key wrapped over 4 lines |
| 06 | Block explorer transaction | hard negative: a tx hash looks like a key |
| 07 | Grocery receipt | negative |
| 08 | SeedQR backup | seed hidden inside a QR code |
| 09 | Kids' spelling list of 12 BIP39 words | hard negative: invalid checksum |

## Model setup

| | |
|---|---|
| Model | `qvac/VisionPsy2-850M`: GGUF `VisionPsy2-850M-q4_k_m-imat.gguf` + `mmproj-VisionPsy2-850M-q8.gguf` (llama.cpp), or BF16 safetensors (transformers) |
| Settings | image before question · `enable_thinking=False` · greedy (temperature 0) · image tokens 64-16384 (as in the official scripts) |
| Prompts | [`snapsweep/prompts.py`](snapsweep/prompts.py): `TRIAGE`, `READ`, `COUNT` |
| Device | written into RESULTS.md automatically by the eval script |

### What each tool does

| Tool | Job |
|---|---|
| **VisionPsy2-850M** | classifies the image, reads all text, counts visible seed words |
| llama.cpp `llama-server` | runs VisionPsy2 locally (Metal on Mac), bound to 127.0.0.1 |
| OpenCV `QRCodeDetector` | decodes QR codes (a QR payload cannot be "read" by any language model) |
| Python checks (`snapsweep/detectors.py`) | BIP39 repair + checksum, base58check, key and API key patterns, masking |
| Tesseract | baseline only, to measure what VisionPsy2 adds |
| Pillow | thumbnails, blurred copies, test image generation |

### Built this week vs. reused

- **Built:** the whole SnapSweep pipeline, prompts, detectors and checksum repair, decision logic, quarantine/redaction, local web app (English/German), CLI, test-image generator, eval harness.
- **Reused:** VisionPsy2-850M and the loading code pattern from [tether-ai-research/qvac-visionpsy2](https://github.com/tether-ai-research/qvac-visionpsy2), llama.cpp, the official BIP39 English word list, OpenCV, Tesseract, Pillow.

## Privacy and safety by design

- Images never leave the machine. The model server and the app listen on `127.0.0.1` only; the app rejects foreign `Host` headers and only touches files it listed itself.
- No secret is ever printed or stored in full (`--keep-raw` exists for the fictional test set only).
- Quarantine **moves** files into a folder you choose and writes a `manifest.jsonl`, so every move can be undone by hand. Nothing is deleted.

## Tests

```bash
python tests/test_detectors.py     # or: python -m pytest -q
```

The tests cover checksum validation, two-column reordering, misread repair, cut-off seeds, the spelling-list hard negative, 500 random BIP39-heavy sentences (no false seed), wrapped hex keys, WIF, API keys, SeedQR and masking.

## Limitations

See the end of [RESULTS.md](RESULTS.md). In short: English BIP39 only for now; any 12 BIP39 words pass the checksum by chance 1 time in 16; a seed photo so bad that the model calls it `NONE` and fewer than 6 words are readable will be missed.

## License and attribution

Apache-2.0. VisionPsy2-850M is by Tether AI Research and the QVAC team (Apache-2.0), fine-tuned from Qwen3.5-0.8B. The BIP39 word list is from [bitcoin/bips](https://github.com/bitcoin/bips).

All seed phrases and keys in this repository are **fictional public test data**. Never send funds to them.

Made by [ElTanque81](https://github.com/ElTanque81).
