# SnapSweep · Results (Track 01 · Everyday apps)

All images are fictional test data made by `samples/make_samples.py`. Every secret is a public test value. Never send funds to them.

## Setup

| | |
|---|---|
| **llamacpp** | VisionPsy2-850M · Apple M4, 16 GB · macOS 27.2.1 · Python 3.14.8 · 2026-12-22 01:19 |
| **tesseract** | tesseract 5.5.6 · Apple M4, 16 GB · macOS 27.2.1 · Python 3.14.8 · 2026-12-22 01:19 |
| Settings | greedy (temperature 0), enable_thinking=False, image before question |
| Prompts | `snapsweep/prompts.py` (TRIAGE, READ, COUNT) |

## Summary

| Backend | Secrets flagged (High/Critical) | False alarms on hard negatives | Verdict correct | Avg time / image |
|---|:-:|:-:|:-:|:-:|
| llamacpp (VisionPsy2) | 6/6 | 0/3 | 9/9 | 2.7s |
| tesseract (no VLM, baseline) | 5/6 | 1/3 | 6/9 | 0.1s |

## Every image

| Image | Expected | llamacpp | tesseract |
|---|---|---|---|
| [01_seed_card.png](samples/images/01_seed_card.png) | CRITICAL | CRITICAL ✅ | HIGH ❌ |
| [02_seed_photo_cut_blurry.jpg](samples/images/02_seed_photo_cut_blurry.jpg) | HIGH | HIGH ✅ | CLEAN ❌ |
| [03_seed_note_slanted.jpg](samples/images/03_seed_note_slanted.jpg) | CRITICAL | CRITICAL ✅ | CRITICAL ✅ |
| [04_exchange_api_keys.png](samples/images/04_exchange_api_keys.png) | HIGH | HIGH ✅ | HIGH ✅ |
| [05_wallet_export_key.png](samples/images/05_wallet_export_key.png) | CRITICAL | CRITICAL ✅ | CRITICAL ✅ |
| [06_tx_explorer_hash.png](samples/images/06_tx_explorer_hash.png) | REVIEW | REVIEW ✅ | CLEAN ✅ |
| [07_grocery_receipt.jpg](samples/images/07_grocery_receipt.jpg) | CLEAN | CLEAN ✅ | CLEAN ✅ |
| [08_seedqr_backup.png](samples/images/08_seedqr_backup.png) | CRITICAL | CRITICAL ✅ | CRITICAL ✅ |
| [09_spelling_list.png](samples/images/09_spelling_list.png) | REVIEW | REVIEW ✅ | HIGH ❌ |

## Three examples in detail

For each: the image, what we expected, VisionPsy2's original answers, and the final result. **Repairs made by SnapSweep are marked with ↳.**

### 01_seed_card.png

<img src="samples/images/01_seed_card.png" width="360">

**Expected:** CRITICAL: Printed 12-word recovery phrase in two columns; checksum is valid.

**VisionPsy2 triage answer:** `RECOVERY PHRASE`

**VisionPsy2 reading (original model answer):**

```
RECOVERY PHRASE
Write down these 12 words in order. Keep them offline.
1. couch
2. alien
3. original
4. hurry
5. lamp
6. miracle
7. wire
8. kit
9. garage
10. indoor
11. decade
12. detail
```

**Final result:** CRITICAL ✅

- 12-word BIP39 recovery phrase, checksum valid · `12 words (hidden)`
- time: 2.01s for 2 model calls

### 02_seed_photo_cut_blurry.jpg

<img src="samples/images/02_seed_photo_cut_blurry.jpg" width="360">

**Expected:** HIGH: Blurry phone photo of a handwritten seed. Words 11-12 are cut off, word 5 is smudged, so no checksum can pass. It must still be flagged.

**VisionPsy2 triage answer:** `NONE`

**VisionPsy2 reading (original model answer):**

```
wallet backup (don't lose!)
1. drive
2. thunder
3. alone
4. maximum
5. team
6. insect
7. over
8. science
9. electric
10. knife
```

**VisionPsy2 word count answer:** `10`

**Final result:** HIGH ✅

- 10 BIP39 words in a row, but no valid checksum - probably a recovery phrase that is cut off, blurry or misread · `10 of 12/24 words readable`
- _VisionPsy2 counts 10 numbered words in the image_
- _Checks overruled the model's label: it said NONE, but its own reading contains a likely secret_
- time: 3.34s for 3 model calls

### 03_seed_note_slanted.jpg

<img src="samples/images/03_seed_note_slanted.jpg" width="360">

**Expected:** CRITICAL: Slanted handwritten seed, all 12 words visible, word 5 partly smudged. Repair + checksum should recover it.

**VisionPsy2 triage answer:** `SEED_PHRASE`

**VisionPsy2 reading (original model answer):**

```
wallet backup (don't lose!)
1. immense
2. general
3. rather
4. side
5. spoil
6. flat
7. since
8. reduce
9. during
10. physical
11. hold
12. job
```

**Final result:** CRITICAL ✅

- 12-word BIP39 recovery phrase, checksum valid · `12 words (hidden)`
- time: 2.45s for 2 model calls

## One difficult case for QVAC Research

**Image:** `02_seed_photo_cut_blurry.jpg`: a blurry, slanted phone photo of a handwritten recovery phrase. The last two lines leave the frame and word 5 is smudged.

**What we expected:** read words 1-10 exactly, and say that the numbered list continues below the edge of the photo (numbers 11 and 12 must exist on the paper).

**What VisionPsy2 returned:**

```
wallet backup (don't lose!)
1. drive
2. thunder
3. alone
4. maximum
5. team
6. insect
7. over
8. science
9. electric
10. knife
```

Word count answer: `10` · final verdict: **HIGH**

**What went well:** compare the reading with the ground truth in `samples/make_samples.py`. In our run every visible word, including the smudged word 5, was read correctly, and no words were invented for the cut-off lines.

**What we'd like Research to improve:** the model never says that text is cut off. Asked how many numbered words are in the image, it answers with the visible count (10), although a list that stops at "10." at the very edge of a photo clearly continues. A way to mark truncated or unreadable text (for example `[cut off]` or `[unclear]`) would let apps tell "this is all there is" apart from "there is more outside the frame". For secrets that difference matters: SnapSweep can only call a seed incomplete because of its own checksum, not because the model told it.

## What VisionPsy2 adds over classic OCR

Same pipeline and same checks, with only the reader swapped. VisionPsy2: **9/9** verdicts correct, 6/6 secrets flagged, 0 false alarms. Tesseract: **6/9**, 5/6, 1.

Images where only VisionPsy2 got it right: `01_seed_card.png`, `02_seed_photo_cut_blurry.jpg`, `09_spelling_list.png`. The difference comes from reading quality: VisionPsy2 reads handwriting on a blurry, slanted photo and keeps numbered lists in order, where classic OCR returns little or garbled text.

The category label (TRIAGE) matched our expectation on **7/9** images (answers like `RECOVERY PHRASE` are mapped to SEED_PHRASE). At 850M it is a useful hint but not reliable on its own, so SnapSweep never lets a label alone mark an image clean: the reading and the checks decide.

## What can still go wrong

- A real seed photographed so badly that fewer than 6 words are readable and the model labels it NONE would pass as CLEAN.
- Any 12 BIP39 words have a 1 in 16 chance of a valid checksum. While building the test set, our own first spelling list hit exactly that case. Such a list is reported as CRITICAL: a false alarm, but on the safe side.
- Seeds in other BIP39 languages (Spanish, Japanese, …) are not checked yet.
- Wallet exports in exotic formats (Solana base58 64-byte keys, keystore JSON) are only caught if labelled.
