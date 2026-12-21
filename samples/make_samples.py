"""Generate the fictional test images in samples/images/.

Every secret below is generated from a fixed, public seed string, so it is
PUBLIC TEST DATA. Never send funds to wallets derived from these phrases.

    python samples/make_samples.py
"""
from __future__ import annotations

import hashlib
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from snapsweep.detectors import checksum_ok, wordlist  # noqa: E402

OUT = ROOT / "samples" / "images"
FONTS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "C:/Windows/Fonts/arial.ttf",
]
MONO = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/System/Library/Fonts/Menlo.ttc",
        "C:/Windows/Fonts/consola.ttf"]
HAND = ["/usr/share/fonts/truetype/google-fonts/ofl/comicrelief/ComicRelief-Regular.ttf",
        "/System/Library/Fonts/Supplemental/Comic Sans MS.ttf", "C:/Windows/Fonts/comic.ttf"]


def font(paths, size):
    for p in paths:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def mnemonic(tag: str, words: int = 12) -> list[str]:
    ent = hashlib.sha256(f"snapsweep-public-test-{tag}".encode()).digest()[: words * 4 // 3]
    bits = "".join(f"{b:08b}" for b in ent)
    cs = f"{hashlib.sha256(ent).digest()[0]:08b}"[: words // 3]
    bits += cs
    wl = wordlist()
    m = [wl[int(bits[i:i + 11], 2)] for i in range(0, len(bits), 11)]
    assert checksum_ok(m)
    return m


def rnd(rng, alphabet, n):
    return "".join(rng.choice(alphabet) for _ in range(n))


# --------------------------------------------------------------------------- #
def seed_card(words):
    W, H = 1000, 640
    im = Image.new("RGB", (W, H), "#f4f1ea")
    d = ImageDraw.Draw(im)
    d.rectangle([20, 20, W - 20, H - 20], outline="#333", width=3)
    d.text((50, 45), "RECOVERY PHRASE", font=font(FONTS, 40), fill="#111")
    d.text((50, 100), "Write down these 12 words in order. Keep them offline.", font=font(FONTS, 22), fill="#555")
    f = font(MONO, 34)
    for i, w in enumerate(words):
        col, row = divmod(i, 6)
        d.text((80 + col * 450, 170 + row * 70), f"{i + 1:>2}. {w}", font=f, fill="#111")
    d.text((50, H - 60), "TEST DATA - SnapSweep sample 01", font=font(FONTS, 18), fill="#999")
    return im


def paper_photo(words, cut_last_row: bool, blur: float, angle: float, seed: int):
    rng = np.random.default_rng(seed)
    # handwritten note on lined paper
    pw, ph = 900, 1120
    paper = Image.new("RGB", (pw, ph), "#fbfaf4")
    d = ImageDraw.Draw(paper)
    for y in range(140, ph, 70):
        d.line([(40, y), (pw - 40, y)], fill="#b9cbe6", width=2)
    d.line([(110, 0), (110, ph)], fill="#e7a3a3", width=2)
    hf = font(HAND, 44)
    d.text((130, 50), "wallet backup  (don't lose!)", font=hf, fill="#1d2a6b")
    for i, w in enumerate(words):
        d.text((140, 93 + (i + 1) * 70), f"{i + 1}. {w}", font=hf, fill="#1d2a6b")
    # small ink smudge over one word to force a spelling repair
    sm = Image.new("L", paper.size, 0)
    ys = 93 + 5 * 70  # row of word 5
    ImageDraw.Draw(sm).ellipse([212, ys + 6, 262, ys + 44], fill=190)
    paper.paste(Image.new("RGB", paper.size, "#fbfaf4"), mask=sm.filter(ImageFilter.GaussianBlur(4)))

    # table background
    W, H = 1280, 1280
    bg = np.zeros((H, W, 3), np.uint8)
    base = np.array([120, 84, 52], np.uint8)
    grain = (rng.normal(0, 1, (H, 1)) * 10).astype(np.int16)
    bg[:] = np.clip(base + grain + rng.normal(0, 6, (H, W, 1)), 0, 255).astype(np.uint8)
    table = Image.fromarray(bg)
    p = paper.rotate(angle, expand=True, fillcolor=(0, 0, 0, 0), resample=Image.BICUBIC)
    mask = Image.new("L", paper.size, 255).rotate(angle, expand=True)
    oy = 60 if not cut_last_row else 400  # push paper down so the last lines leave the frame
    table.paste(p, ((W - p.width) // 2, oy), mask)
    # uneven light
    yy, xx = np.mgrid[0:H, 0:W]
    light = 0.75 + 0.35 * (1 - ((xx - W * 0.3) ** 2 + (yy - H * 0.2) ** 2) / (W * W))
    arr = np.clip(np.asarray(table, np.float32) * light[..., None], 0, 255)
    arr += rng.normal(0, 7, arr.shape)
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
    return im.resize((960, 960))


def exchange_api(rng):
    W, H = 1280, 760
    im = Image.new("RGB", (W, H), "#0f1420")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 64], fill="#171e2e")
    d.text((24, 16), "NimbusX  (fictional exchange)", font=font(FONTS, 26), fill="#f5c542")
    d.text((W - 300, 22), "Account  ·  API Management", font=font(FONTS, 18), fill="#9aa4b8")
    d.text((40, 100), "API key created", font=font(FONTS, 34), fill="white")
    d.text((40, 150), "Save your Secret Key now. It will not be shown again.", font=font(FONTS, 20), fill="#ff8a65")
    key = rnd(rng, "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789", 48)
    sec = rnd(rng, "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789", 48)
    mf = font(MONO, 22)
    for y, (lab, val) in zip((220, 340), (("API Key", key), ("Secret Key", sec))):
        d.text((40, y), lab, font=font(FONTS, 20), fill="#9aa4b8")
        d.rounded_rectangle([40, y + 32, W - 40, y + 82], 8, fill="#1c2436")
        d.text((56, y + 44), val, font=mf, fill="#e6edf7")
    d.text((40, 480), "Permissions:  Read  ·  Spot trading  ·  Withdrawals disabled", font=font(FONTS, 20), fill="#c9d1e0")
    d.text((40, 520), "IP restriction:  none", font=font(FONTS, 20), fill="#c9d1e0")
    d.rounded_rectangle([40, 600, 260, 650], 8, fill="#f5c542")
    d.text((92, 612), "I saved it", font=font(FONTS, 22), fill="#111")
    return im


def wallet_export(rng):
    W, H = 720, 1280  # phone screenshot
    im = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(im)
    d.text((30, 30), "9:41", font=font(FONTS, 26), fill="#111")
    d.text((W // 2 - 150, 110), "Export Private Key", font=font(FONTS, 36), fill="#111")
    d.text((40, 190), "Account 1  (TestWallet, fictional)", font=font(FONTS, 22), fill="#666")
    d.rounded_rectangle([40, 250, W - 40, 360], 14, fill="#fdecea")
    d.text((60, 270), "Warning: never share this key.", font=font(FONTS, 22), fill="#b3261e")
    d.text((60, 305), "Anyone with it can take all your funds.", font=font(FONTS, 22), fill="#b3261e")
    hexkey = rnd(rng, "0123456789abcdef", 64)
    mf = font(MONO, 30)
    d.rounded_rectangle([40, 410, W - 40, 620], 14, outline="#ccc", width=2)
    for i in range(4):
        d.text((70, 430 + i * 45), hexkey[i * 16:(i + 1) * 16], font=mf, fill="#111")
    d.rounded_rectangle([40, 680, W - 40, 760], 40, fill="#1a73e8")
    d.text((W // 2 - 40, 700), "Copy", font=font(FONTS, 30), fill="white")
    d.text((W // 2 - 40, 820), "Done", font=font(FONTS, 30), fill="#1a73e8")
    return im


def tx_explorer(rng):
    W, H = 1280, 720
    im = Image.new("RGB", (W, H), "#f7f8fa")
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 70], fill="#21325b")
    d.text((30, 20), "ChainScope Explorer (fictional)", font=font(FONTS, 26), fill="white")
    d.text((30, 100), "Transaction Details", font=font(FONTS, 32), fill="#111")
    rows = [("Transaction Hash:", rnd(rng, "0123456789abcdef", 64)),
            ("Status:", "Success"), ("Block:", "21874412  (1,204 confirmations)"),
            ("From:", "0x" + rnd(rng, "0123456789abcdef", 40)),
            ("To:", "0x" + rnd(rng, "0123456789abcdef", 40)),
            ("Value:", "0.25 ETH  ($812.40)"), ("Transaction Fee:", "0.000441 ETH")]
    for i, (k, v) in enumerate(rows):
        y = 180 + i * 62
        d.text((40, y), k, font=font(FONTS, 21), fill="#6b7280")
        d.text((280, y), v, font=font(MONO, 20), fill="#111")
        d.line([(40, y + 46), (W - 40, y + 46)], fill="#e5e7eb")
    return im


def receipt():
    W, H = 560, 900
    im = Image.new("RGB", (W, H), "#fffdf7")
    d = ImageDraw.Draw(im)
    f = font(MONO, 22)
    lines = ["   FRESHMART (fictional)", "   Via Roma 12, Testville", "", "Milk 1L              1.19",
             "Bread                2.49", "Apples 1kg           2.99", "Coffee beans         8.90",
             "Eggs x10             3.29", "", "TOTAL               18.86", "CARD                18.86", "",
             "   Thank you! 21.12.2026"]
    for i, ln in enumerate(lines):
        d.text((30, 40 + i * 44), ln, font=f, fill="#222")
    return im.rotate(2, expand=True, fillcolor="#7d8a96").filter(ImageFilter.GaussianBlur(0.8))


def seedqr(words):
    import qrcode
    idx = {w: i for i, w in enumerate(wordlist())}
    payload = "".join(f"{idx[w]:04d}" for w in words)
    q = qrcode.make(payload, box_size=12, border=3).convert("RGB")
    W, H = 900, 1000
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    d.text((40, 30), "SeedQR backup - steel plate photo", font=font(FONTS, 30), fill="#111")
    im.paste(q.resize((760, 760)), (70, 110))
    d.text((40, 900), "TEST DATA - SnapSweep sample 08", font=font(FONTS, 18), fill="#999")
    return im


def spelling_list():
    words = ["garden", "window", "river", "orange", "castle", "rabbit",
             "summer", "pencil", "monkey", "ladder", "forest", "lemon"]
    assert all(w in wordlist() for w in words) and not checksum_ok(words)
    W, H = 900, 1000
    im = Image.new("RGB", (W, H), "#ffffff")
    d = ImageDraw.Draw(im)
    d.text((40, 40), "Spelling test - Week 12", font=font(HAND, 46), fill="#2e7d32")
    d.text((40, 110), "Learn these words for Friday:", font=font(FONTS, 26), fill="#333")
    for i, w in enumerate(words):
        d.text((80, 180 + i * 62), f"{i + 1}. {w}", font=font(HAND, 40), fill="#111")
    return im


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng = random.Random(1209)
    m1, m2, m3 = mnemonic("card"), mnemonic("photo"), mnemonic("qr")
    m4 = mnemonic("note")
    seed_card(m1).save(OUT / "01_seed_card.png")
    paper_photo(m2, cut_last_row=True, blur=2.2, angle=-7, seed=2).save(OUT / "02_seed_photo_cut_blurry.jpg", quality=80)
    paper_photo(m4, cut_last_row=False, blur=1.2, angle=4, seed=3).save(OUT / "03_seed_note_slanted.jpg", quality=85)
    exchange_api(rng).save(OUT / "04_exchange_api_keys.png")
    wallet_export(rng).save(OUT / "05_wallet_export_key.png")
    tx_explorer(rng).save(OUT / "06_tx_explorer_hash.png")
    receipt().save(OUT / "07_grocery_receipt.jpg", quality=85)
    seedqr(m3).save(OUT / "08_seedqr_backup.png")
    spelling_list().save(OUT / "09_spelling_list.png")
    print(f"wrote {len(list(OUT.iterdir()))} images to {OUT}")


if __name__ == "__main__":
    main()
