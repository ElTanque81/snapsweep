"""Model-free tests for the detectors: python -m pytest -q  (or python tests/test_detectors.py)"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from snapsweep.detectors import checksum_ok, find_keys, find_seed, mask, scan_text, seedqr_to_text, wordlist  # noqa

# Public BIP39 test vector (Trezor vectors): never use for funds.
VECTOR = "legal winner thank year wave sausage worth useful legal winner thank yellow".split()


def numbered(words, cols=2):
    rows = len(words) // cols
    lines = []
    for r in range(rows):  # read row by row, like a VLM reading a two-column card
        lines.append("   ".join(f"{r + 1 + c * rows}. {words[r + c * rows]}" for c in range(cols)))
    return "\n".join(lines)


def test_vector_checksum():
    assert checksum_ok(VECTOR)
    assert not checksum_ok(VECTOR[:-1] + ["zoo"])


def test_two_column_card_is_reordered():
    f = find_seed("RECOVERY PHRASE\n" + numbered(VECTOR))
    assert f and f.kind == "seed_phrase" and f.severity == "critical"


def test_misread_word_is_repaired_by_prefix_and_checksum():
    bad = VECTOR.copy()
    bad[4] = "wavc"      # blurry 'wave'
    bad[6] = "worthh"    # doubled letter
    f = find_seed(numbered(bad, cols=1))
    assert f.kind == "seed_phrase" and len(f.corrections) == 2
    assert "wav" not in " ".join(f.corrections)  # repairs never leak the word


def test_cut_off_seed_is_high_not_critical():
    f = find_seed(numbered(VECTOR[:10], cols=1))
    assert f.kind == "seed_fragment" and f.severity == "high"


def test_complete_word_list_with_bad_checksum_is_only_review():
    words = ["garden", "window", "river", "orange", "castle", "rabbit",
             "summer", "pencil", "monkey", "ladder", "forest", "lemon"]
    f = find_seed(numbered(words, cols=1))
    assert f.severity == "review"


def test_sentence_number_is_not_a_word_number():
    # Real VisionPsy2 output for samples/images/01_seed_card.png (fictional test seed).
    text = ("RECOVERY PHRASE\nWrite down these 12 words in order. Keep them offline.\n"
            "1. couch\n2. alien\n3. original\n4. hurry\n5. lamp\n6. miracle\n7. wire\n8. kit\n"
            "9. garage\n10. indoor\n11. decade\n12. detail")
    f = find_seed(text)
    assert f.kind == "seed_phrase" and not f.corrections


def test_triage_parsing():
    from snapsweep.prompts import parse_category
    assert parse_category("RECOVERY PHRASE") == "SEED_PHRASE"
    assert parse_category("WALLET BACKUP") == "SEED_PHRASE"
    assert parse_category("NONE") == "NONE"
    assert parse_category("Private key") == "PRIVATE_KEY"


def test_plain_line_seed():
    assert find_seed(" ".join(VECTOR)).kind == "seed_phrase"


def test_prose_full_of_bip39_words_is_not_a_seed():
    rng = random.Random(7)
    wl = wordlist()
    stop = ["the", "and", "of", "to", "in", "is", "that", "it", "with", "for", "on", "we"]
    hits = 0
    for _ in range(500):
        sentence = []
        for _ in range(rng.randint(15, 40)):
            sentence.append(rng.choice(wl) if rng.random() < 0.7 else rng.choice(stop))
        if find_seed(" ".join(sentence).capitalize() + "."):
            hits += 1
    assert hits == 0, hits


def test_hex_needs_a_private_key_label():
    h = "95f119ab9e318a0260db1219dd00fb8941c536de8c80c19061f2111b0530dc1b"
    assert find_keys(f"Transaction Hash: {h}")[0].severity == "review"
    assert find_keys(f"Export Private Key\nNever share this key\n{h}")[0].severity == "critical"


def test_hex_wrapped_over_lines():
    h = "b6139ef1a88870f9f42dccb86bdd0b3aa685c091f636cd688951a24ce3fef803"
    text = "Export Private Key\n" + "\n".join(h[i:i + 16] for i in range(0, 64, 16))
    assert [f.kind for f in find_keys(text)] == ["hex_key"]


def test_wif():
    # Well-known example WIF from the Bitcoin wiki (public, empty).
    f = find_keys("5HueCGU8rMjxEXxiPuD5BDku4MkFqeZyd4dZ1jvhTVqvbTLvyTJ")
    assert f and f[0].kind == "wif"
    assert not find_keys("5HueCGU8rMjxEXxiPuD5BDku4MkFqeZyd4dZ1jvhTVqvbTLvyTK")  # bad checksum


def test_api_keys_and_labels():
    kinds = [f.kind for f in scan_text("OPENAI sk-proj-abcdefghijklmnopqrstuvwx123\nSecret Key\n9fKq2LmZp0Xw7Tn4Rb8Ys1Vd")]
    assert "api_key" in kinds and "labelled_secret" in kinds
    assert not scan_text("API key: create new key")


def test_seedqr():
    idx = {w: i for i, w in enumerate(wordlist())}
    payload = "".join(f"{idx[w]:04d}" for w in VECTOR)
    assert seedqr_to_text(payload).split() == VECTOR


def test_mask_never_reveals_secret():
    s = "sk_live_51HxyzABCDEFGHIJKLMNOP"
    m = mask(s, 3)
    assert s[3:] not in m and m.startswith("sk_")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
