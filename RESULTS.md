# SnapSweep · Results (Track 01 · Everyday apps)

All images are fictional test data made by `samples/make_samples.py`. Every secret is a public test value. Never send funds to them.

> **VisionPsy2 results not generated yet.** Run `bash scripts/run_eval_mac.sh` (or `python eval/run_eval.py --backend llamacpp`) and this file is rebuilt automatically.

## Setup

| | |
|---|---|
| **tesseract** | tesseract 5.3.4 · Linux 6.18.44-fc-v3140 · x86_64 · Python 3.13.18 · 2026-12-21 18:17 |
| Settings | greedy (temperature 0), enable_thinking=False, image before question |
| Prompts | `snapsweep/prompts.py` (TRIAGE, READ, COUNT) |

## Summary

| Backend | Secrets flagged (High/Critical) | False alarms on hard negatives | Verdict correct | Avg time / image |
|---|:-:|:-:|:-:|:-:|
| tesseract (no VLM, baseline) | 5/6 | 0/3 | 7/9 | 0.2s |

## Every image

| Image | Expected | tesseract |
|---|---|---|
| [01_seed_card.png](samples/images/01_seed_card.png) | CRITICAL | HIGH ❌ |
| [02_seed_photo_cut_blurry.jpg](samples/images/02_seed_photo_cut_blurry.jpg) | HIGH | CLEAN ❌ |
| [03_seed_note_slanted.jpg](samples/images/03_seed_note_slanted.jpg) | CRITICAL | CRITICAL ✅ |
| [04_exchange_api_keys.png](samples/images/04_exchange_api_keys.png) | HIGH | HIGH ✅ |
| [05_wallet_export_key.png](samples/images/05_wallet_export_key.png) | CRITICAL | CRITICAL ✅ |
| [06_tx_explorer_hash.png](samples/images/06_tx_explorer_hash.png) | REVIEW | CLEAN ✅ |
| [07_grocery_receipt.jpg](samples/images/07_grocery_receipt.jpg) | CLEAN | CLEAN ✅ |
| [08_seedqr_backup.png](samples/images/08_seedqr_backup.png) | CRITICAL | CRITICAL ✅ |
| [09_spelling_list.png](samples/images/09_spelling_list.png) | REVIEW | REVIEW ✅ |

## What can still go wrong

- A real seed photographed so badly that fewer than 6 words are readable and the model labels it NONE would pass as CLEAN.
- Any 12 BIP39 words have a 1 in 16 chance of a valid checksum. While building the test set, our own first spelling list hit exactly that case. Such a list is reported as CRITICAL: a false alarm, but on the safe side.
- Seeds in other BIP39 languages (Spanish, Japanese, …) are not checked yet.
- Wallet exports in exotic formats (Solana base58 64-byte keys, keystore JSON) are only caught if labelled.
