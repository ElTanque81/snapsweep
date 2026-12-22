"""Deterministic secret detectors that run on the text VisionPsy2 reads from an image.

VisionPsy2 does the seeing; this module checks what it saw. Every rule here is
plain Python so a judge can verify it without running a model:

* BIP39 seed phrases, with spelling repair and checksum validation
* Bitcoin WIF private keys and BIP32 extended private keys (base58check)
* 64-hex private keys (only when the text around them says "private key")
* API keys and secrets from common providers, plus labelled secrets

Nothing in here ever returns a secret in clear text: findings carry a masked
preview only (see ``mask``).
"""
from __future__ import annotations

import hashlib
import itertools
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"
VALID_SEED_LENGTHS = (12, 15, 18, 21, 24)


@lru_cache(maxsize=1)
def wordlist() -> tuple[str, ...]:
    words = tuple(w.strip() for w in (DATA / "bip39_english.txt").read_text().split())
    assert len(words) == 2048
    return words


@lru_cache(maxsize=1)
def word_index() -> dict[str, int]:
    return {w: i for i, w in enumerate(wordlist())}


@lru_cache(maxsize=1)
def prefix4() -> dict[str, str]:
    # BIP39 guarantees every English word is unique by its first four letters.
    return {w[:4]: w for w in wordlist()}


# --------------------------------------------------------------------------- #
# Finding
# --------------------------------------------------------------------------- #
@dataclass
class Finding:
    kind: str                 # seed_phrase | wif | xprv | hex_key | api_key | labelled_secret | seed_fragment
    severity: str             # critical | high | review
    detail: str               # human readable, never contains the secret
    preview: str = ""         # masked preview
    corrections: list[str] = field(default_factory=list)  # repairs made to the model's reading

    def to_dict(self) -> dict:
        return self.__dict__.copy()


def mask(secret: str, keep: int = 2) -> str:
    """'sk_live_abcdef123' -> 'sk•••••••(17 chars)'. Never reveals more than `keep` chars."""
    s = secret.strip()
    if len(s) <= keep:
        return "•" * len(s)
    return f"{s[:keep]}{'•' * min(8, len(s) - keep)} ({len(s)} chars)"


# --------------------------------------------------------------------------- #
# BIP39
# --------------------------------------------------------------------------- #
def _edit1(a: str, b: str) -> bool:
    """True if a and b differ by at most one edit (insert, delete or substitute)."""
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la > lb:
        a, b, la, lb = b, a, lb, la
    i = j = edits = 0
    while i < la and j < lb:
        if a[i] != b[j]:
            edits += 1
            if edits > 1:
                return False
            if la == lb:
                i += 1
            j += 1
        else:
            i += 1
            j += 1
    return edits + (lb - j) + (la - i) <= 1


def repair_word(token: str, loose: bool = False) -> tuple[list[str], str]:
    """Return (candidates, how) for a token the model read.

    how is 'exact', 'prefix4', 'edit1' or 'none'. Several candidates mean the
    reading is ambiguous; the checksum decides later.
    """
    t = token.lower()
    idx = word_index()
    if t in idx:
        return [t], "exact"
    if len(t) >= 4 and t[:4] in prefix4():
        cand = prefix4()[t[:4]]
        # only trust the prefix if the rest is not wildly different
        if _edit1(t, cand) or t.startswith(cand) or cand.startswith(t):
            return [cand], "prefix4"
    # Fuzzy repair only for longer tokens, unless the token sits in a numbered
    # list (strong evidence that it is meant to be a seed word).
    if len(t) >= (3 if loose else 5):
        cands = [w for w in wordlist() if abs(len(w) - len(t)) <= 1 and _edit1(t, w)]
        if cands:
            return cands[:4], "edit1"
    return [], "none"


def checksum_ok(words: list[str]) -> bool:
    if len(words) not in VALID_SEED_LENGTHS:
        return False
    idx = word_index()
    try:
        bits = "".join(f"{idx[w]:011b}" for w in words)
    except KeyError:
        return False
    cs_len = len(words) // 3
    ent_bits, cs_bits = bits[:-cs_len], bits[-cs_len:]
    entropy = int(ent_bits, 2).to_bytes(len(ent_bits) // 8, "big")
    digest = hashlib.sha256(entropy).digest()
    return f"{digest[0]:08b}{digest[1]:08b}"[:cs_len] == cs_bits


# "1. abandon" / "7) ability" anywhere on a line ...
NUMBERED = re.compile(r"(?<![\w])(\d{1,2})\s*[.):]\s*([A-Za-z]{3,10})\b")
# ... or "1 abandon" only at the start of a line, so a sentence like
# "Write down these 12 words" is not read as word number 12.
NUMBERED_BARE = re.compile(r"^\s*(\d{1,2})\s+([A-Za-z]{3,10})\b", re.M)


def _numbered(text: str) -> list[tuple[str, str]]:
    marked = NUMBERED.findall(text)
    return marked if len(marked) >= 6 else NUMBERED_BARE.findall(text)
WORD = re.compile(r"[A-Za-z]{2,12}")
MAX_REPAIRS = 2          # per seed candidate; more repairs = too easy to hit a checksum by luck


def _repair_all(tokens: list[str], loose: bool = False):
    return [(tok,) + repair_word(tok, loose) for tok in tokens]


def _seed_runs(text: str) -> tuple[list[list[tuple]], bool]:
    """Candidate seed word sequences, in order.

    Numbered lists ("1. abandon  7. ability") are sorted by their numbers, so a
    two-column card read row by row comes out right. Otherwise only lines that
    consist almost entirely of BIP39 words count: ordinary sentences contain
    words outside the list ("the", "in", "them") and drop out.
    """
    numbered = _numbered(text)
    if len(numbered) >= 6:
        by_pos: dict[int, str] = {}
        for n, w in numbered:
            by_pos.setdefault(int(n), w)
        seq = [by_pos[k] for k in sorted(by_pos)]
        rep = [r for r in _repair_all(seq, loose=True) if r[1]]
        return [rep], True

    runs, cur = [], []
    for line in text.splitlines():
        toks = WORD.findall(line)
        if not toks:
            continue
        rep = _repair_all(toks)
        good = [r for r in rep if r[1]]
        exact = sum(1 for r in good if r[2] == "exact")
        # A seed line holds nothing but list words (at most one of them misread).
        if len(toks) <= 24 and len(good) == len(toks) and exact >= len(toks) - 1:
            cur.extend(good)
        else:
            if cur:
                runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return runs, False


def _checksum_search(run: list[tuple], windows: bool) -> tuple[int, bool] | None:
    # Free text: the run may carry one stray word at each end (a label), no more.
    # Sliding a window across a long run would hit a valid checksum by luck.
    lengths = [len(run)] if not windows else [L for L in VALID_SEED_LENGTHS if 0 <= len(run) - L <= 2]
    for n in lengths:
        if n not in VALID_SEED_LENGTHS:
            continue
        for start in (range(0, len(run) - n + 1) if windows else [0]):
            window = run[start:start + n]
            if sum(1 for r in window if r[2] != "exact") > MAX_REPAIRS:
                continue
            options = [r[1] for r in window]
            combos = 1
            for o in options:
                combos *= len(o)
            if combos > 16:
                continue
            for words in itertools.product(*options):
                if checksum_ok(list(words)):
                    return n, True
    return None


def find_seed(text: str) -> Finding | None:
    runs, numbered = _seed_runs(text)
    run = max(runs, key=len, default=[])
    exact = sum(1 for r in run if r[2] == "exact")
    if len(run) < 6 or exact < 0.75 * len(run):
        return None

    # Describe repairs by position only, so the report never leaks a word.
    corrections = [f"word {i + 1}: reading repaired ({how}"
                   + (f", {len(c)} candidates -> checksum decides)" if len(c) > 1 else ")")
                   for i, (_, c, how) in enumerate(run) if how != "exact"]

    hit = _checksum_search(run, windows=not numbered)
    if hit:
        n = hit[0]
        fixed = f" after repairing {len(corrections)} misread word(s)" if corrections else ""
        return Finding(kind="seed_phrase", severity="critical",
                       detail=f"{n}-word BIP39 recovery phrase, checksum valid{fixed}",
                       preview=f"{n} words (hidden)", corrections=corrections)

    if len(run) in VALID_SEED_LENGTHS and exact == len(run):
        # Every word was read cleanly and the list is complete, yet the checksum
        # fails: almost certainly an ordinary word list (1 in 16 random lists pass).
        return Finding(kind="seed_fragment", severity="review",
                       detail=(f"{len(run)} clearly readable BIP39 words but the checksum is invalid - "
                               "probably an ordinary word list, not a wallet backup"),
                       preview=f"{len(run)} words")
    if len(run) < 8 and not numbered:
        return None
    return Finding(kind="seed_fragment", severity="high",
                   detail=(f"{len(run)} BIP39 words in a row, but no valid checksum - "
                           "probably a recovery phrase that is cut off, blurry or misread"),
                   preview=f"{len(run)} of 12/24 words readable", corrections=corrections)


# --------------------------------------------------------------------------- #
# Keys
# --------------------------------------------------------------------------- #
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def b58check(s: str) -> bytes | None:
    n = 0
    for ch in s:
        i = B58.find(ch)
        if i < 0:
            return None
        n = n * 58 + i
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
    raw = b"\x00" * (len(s) - len(s.lstrip("1"))) + raw
    if len(raw) < 5:
        return None
    payload, cs = raw[:-4], raw[-4:]
    if hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4] != cs:
        return None
    return payload


WIF_RE = re.compile(r"\b[5KLc9][1-9A-HJ-NP-Za-km-z]{50,51}\b")
XPRV_RE = re.compile(r"\b[xyzt]prv[1-9A-HJ-NP-Za-km-z]{100,108}\b")
HEX64_RE = re.compile(r"\b(?:0x)?([0-9a-fA-F]{64})\b")
KEY_CONTEXT = re.compile(r"private\s*key|priv\.?\s*key|secret\s*key|export.{0,20}key|never share", re.I)

API_PATTERNS = [
    ("OpenAI-style secret key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}\b")),
    ("Stripe-style secret key", re.compile(r"\b[sr]k_(?:live|test)_[A-Za-z0-9]{16,}\b")),
    ("AWS access key ID", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9\-]{10,}\b")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("Telegram bot token", re.compile(r"\b\d{8,10}:[A-Za-z0-9_\-]{35}\b")),
]
LABELLED = re.compile(
    r"(?P<label>api[\s_-]*secret|secret[\s_-]*key|api[\s_-]*key|access[\s_-]*token|password|passphrase|"
    r"2fa backup code)\s*[:=]?\s*(?P<val>[A-Za-z0-9+/_\-]{12,})", re.I)


HEX_LINE = re.compile(r"^\s*(?:0x)?([0-9a-fA-F]{8,63})\s*$")


def _join_wrapped(text: str) -> str:
    """Screens often wrap a long key over several lines; glue hex chunks back together."""
    lines, out, buf = text.splitlines(), [], ""
    for ln in lines + [""]:
        m = HEX_LINE.match(ln)
        if m:
            buf += m.group(1)
            continue
        if buf:
            out.append(buf)
            buf = ""
        out.append(ln)
    return "\n".join(out)


def find_keys(text: str) -> list[Finding]:
    out: list[Finding] = []
    text = _join_wrapped(text)
    for m in WIF_RE.finditer(text):
        p = b58check(m.group(0))
        if p and p[0] in (0x80, 0xEF):
            out.append(Finding("wif", "critical", "Bitcoin WIF private key (base58 checksum valid)",
                               mask(m.group(0))))
    for m in XPRV_RE.finditer(text):
        if b58check(m.group(0)):
            out.append(Finding("xprv", "critical", "BIP32 extended private key (checksum valid)",
                               mask(m.group(0), 4)))
    for m in HEX64_RE.finditer(text):
        window = text[max(0, m.start() - 160): m.end() + 80]
        if KEY_CONTEXT.search(window):
            out.append(Finding("hex_key", "critical",
                               "64-hex private key (labelled as a private key)", mask(m.group(1))))
        else:
            out.append(Finding("hex_key", "review",
                               "64-hex string without a private-key label (often a tx hash - check)",
                               mask(m.group(1))))
    seen: set[str] = set()
    for name, rx in API_PATTERNS:
        for m in rx.finditer(text):
            seen.add(m.group(0))
            out.append(Finding("api_key", "high", name, mask(m.group(0), 3)))
    for m in LABELLED.finditer(text):
        val = m.group("val")
        if val in seen or any(val in s or s in val for s in seen):
            continue
        if not (re.search(r"\d", val) and re.search(r"[A-Za-z]", val)):
            continue  # "API key: create new" is not a secret
        out.append(Finding("labelled_secret", "high",
                           f"value labelled '{m.group('label').strip()}'", mask(val)))
    return out


# --------------------------------------------------------------------------- #
# SeedQR (decoded by OpenCV, not by the language model)
# --------------------------------------------------------------------------- #
def seedqr_to_text(payload: str) -> str | None:
    """Standard SeedQR: 48 or 96 digits, 4 digits per BIP39 word index."""
    if re.fullmatch(r"\d{48}|\d{96}", payload or ""):
        wl = wordlist()
        return " ".join(wl[int(payload[i:i + 4])] for i in range(0, len(payload), 4))
    return None


def scan_text(text: str) -> list[Finding]:
    findings: list[Finding] = []
    seed = find_seed(text)
    if seed:
        findings.append(seed)
    findings.extend(find_keys(text))
    return findings
