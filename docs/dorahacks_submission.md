# DoraHacks submission draft (VisionPsy Hackathon)

Copy these texts into the DoraHacks Build form. Parts marked ✏️ are still open.

## BUIDL name
SnapSweep: find seed phrases & keys hiding in your photos, 100% on-device

## Track
01 · Everyday apps

## Short description (one line)
SnapSweep uses QVAC VisionPsy2 on your own computer to find crypto recovery phrases, private keys and API keys in photos and screenshots, then quarantines or blurs them. No picture ever leaves the device.

## Who it helps
Crypto holders and developers. People photograph their seed phrase "just for a minute" and screenshot API keys an exchange shows only once. Those pictures sit in camera rolls that sync to the cloud. Text-based secret scanners cannot see inside images, and sending such pictures to a cloud AI defeats the purpose. A small on-device vision model is the missing piece.

## Results in one line
VisionPsy2: 9/9 verdicts correct, 6/6 secrets flagged, 0 false alarms. Same pipeline with Tesseract OCR: 6/9, 5/6, 1 false alarm.

## What we built this week
- A pipeline that asks VisionPsy2 three questions per image (what kind of image, read all text, count the seed words) and checks every answer with deterministic code: BIP39 repair + checksum, base58check for WIF/xprv, labelled 64-hex keys, API key patterns, SeedQR decoding
- Decisions CRITICAL / HIGH / REVIEW / CLEAN with actions: quarantine (move + manifest), blurred copy, HTML report
- A local web app (English/German) with drag & drop, blurred previews and press-and-hold to peek
- A fictional 9-image test set with hard cases and hard negatives, an eval harness kept separate from the app, and a Tesseract baseline that shows what VisionPsy2 adds

## What we reused
VisionPsy2-850M (GGUF q4_k_m-imat + q8 mmproj) and the official loading code pattern, llama.cpp, the BIP39 English word list, OpenCV, Tesseract, Pillow.

## Form questions
**1. Model setup**
VisionPsy2-850M, GGUF q4_k_m-imat with mmproj q8 on llama.cpp `llama-server` (Metal), 127.0.0.1 only. Image before question, enable_thinking=False, temperature 0, image tokens 64-16384. Device: Apple M4 Mac mini, 16 GB, macOS 27.2.1. Average 2.7 s per image. The transformers path (`qvac/VisionPsy2-850M`, BF16) is also supported.

**2. Where to find the results**
`RESULTS.md` in the repo root (raw per-image data in `results/llamacpp.json` and `results/tesseract.json`).

**3. One difficult case for Research**
`samples/images/02_seed_photo_cut_blurry.jpg`: a blurry, slanted photo of a handwritten seed. The last two lines leave the frame and one word is smudged. Expected: words 1-10, with the smudged word marked as uncertain and a note that the numbered list continues past the edge. VisionPsy2 returned all 10 visible words correctly (including the smudged word 5) and invented nothing for the cut-off lines, but its category label said NONE and its word count said 10, with no hint that the numbered list continues past the edge. We'd like the model to mark unreadable or cut-off text explicitly (e.g. `[unclear]`, `[cut off]`) instead of guessing a plausible word, because for secrets a confident guess hides the problem.

## Demo video (≤ 2 min)
https://youtu.be/z8B5pcVxIL8

## Community Reach (optional)
✏️ link + what we learned
