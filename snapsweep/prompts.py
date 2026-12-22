"""The three questions SnapSweep asks VisionPsy2 about every image.

Image first, question second, non-thinking mode, greedy decoding - exactly as
the VisionPsy2 model card recommends.
"""

TRIAGE = """Look at this image. Which ONE category fits best?
SEED_PHRASE - a list of 12 to 24 words used to recover a crypto wallet
PRIVATE_KEY - a long key made of letters and numbers, or a wallet screen that exports a private key
API_KEY - an API key, secret token or password on a website or app screen
QR_CODE - a QR code is the main thing in the image
NONE - none of these
Do not copy text from the image. Answer with the category name only."""

READ = """Read all text in this image exactly as written, line by line, from top to bottom.
Keep the number in front of each word if there is one. Copy long codes character by character.
Do not explain anything. Output only the text."""

COUNT = """How many separate numbered words are written in this image, including any that are cut off or hard to read?
Answer with one number only."""

CATEGORIES = ("SEED_PHRASE", "PRIVATE_KEY", "API_KEY", "QR_CODE", "NONE")


def parse_category(answer: str) -> str:
    a = (answer or "").upper().replace(" ", "_")
    for c in CATEGORIES:
        if c in a:
            return c
    # The small model sometimes answers with the image's own heading instead of a
    # label ("RECOVERY PHRASE", "WALLET BACKUP"); map those to the closest category.
    if any(k in a for k in ("SEED", "RECOVERY", "MNEMONIC", "BACKUP", "SECRET_PHRASE")):
        return "SEED_PHRASE"
    if "PRIVATE" in a or "EXPORT" in a:
        return "PRIVATE_KEY"
    if "API" in a or "TOKEN" in a or "PASSWORD" in a:
        return "API_KEY"
    if "QR" in a:
        return "QR_CODE"
    return "UNKNOWN"


def parse_int(answer: str) -> int | None:
    import re
    m = re.search(r"\d+", answer or "")
    return int(m.group()) if m else None
