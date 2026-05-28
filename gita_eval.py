"""
Gita-Eval: Scripture Verse Validation Tool
SadhakAI Engineering Intern Project
---
Validates verses_sample_gita.csv against bhagavadgitaapi.in
Outputs: report.json and proposed_patches.json
"""

import pandas as pd
import requests
import json
import time
import re
import unicodedata
from difflib import SequenceMatcher

# ── CONFIG ────────────────────────────────────────────────────────────────────
CSV_PATH          = "verses_sample_gita.csv"
API_BASE          = "https://vedicscriptures.github.io/slok"
SANSKRIT_THRESHOLD = 0.92   # flag if similarity < 92%
REQUEST_DELAY     = 0.25    # seconds between API calls
REPORT_PATH       = "report.json"
PATCHES_PATH      = "proposed_patches.json"
# ─────────────────────────────────────────────────────────────────────────────


# ── STEP 1: STRING NORMALIZATION ──────────────────────────────────────────────
def normalize(text: str) -> str:
    """
    Lowercase, strip line breaks, punctuation, Devanagari numerals,
    verse markers (| ||), and extra whitespace.
    """
    if not isinstance(text, str):
        return ""

    # Normalize unicode (NFC)
    text = unicodedata.normalize("NFC", text)

    # Lowercase
    text = text.lower()

    # Remove Devanagari numerals (॥ ४७ etc.) and verse markers
    text = re.sub(r"[०-९0-9]", "", text)          # digits
    text = re.sub(r"[।॥|‖]", "", text)             # Devanagari dandas and pipe
    text = re.sub(r"[!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~]", "", text)

    # Remove line breaks and extra whitespace
    text = re.sub(r"[\r\n\t]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    return text


# ── STEP 2: SANSKRIT SIMILARITY ──────────────────────────────────────────────
def sanskrit_similarity(csv_text: str, api_text: str) -> float:
    """Sequence-based character similarity after normalization."""
    a = normalize(csv_text)
    b = normalize(api_text)
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


# ── STEP 3: SEMANTIC SIMILARITY (TF-IDF COSINE, NO API KEY NEEDED) ───────────
def tokenize(text: str):
    """Simple word tokenizer for English."""
    text = re.sub(r"[^a-z\s]", "", text.lower())
    return text.split()

def tf_idf_cosine(text_a: str, text_b: str) -> float:
    """
    Lightweight TF-IDF cosine similarity between two short texts.
    No external libraries needed.
    """
    tokens_a = tokenize(text_a)
    tokens_b = tokenize(text_b)

    if not tokens_a or not tokens_b:
        return 0.0

    vocab = set(tokens_a) | set(tokens_b)

    def tf(tokens):
        freq = {}
        for t in tokens:
            freq[t] = freq.get(t, 0) + 1
        total = len(tokens)
        return {t: freq[t] / total for t in freq}

    tf_a = tf(tokens_a)
    tf_b = tf(tokens_b)

    # Dot product
    dot = sum(tf_a.get(w, 0) * tf_b.get(w, 0) for w in vocab)

    # Magnitudes
    mag_a = sum(v ** 2 for v in tf_a.values()) ** 0.5
    mag_b = sum(v ** 2 for v in tf_b.values()) ** 0.5

    if mag_a == 0 or mag_b == 0:
        return 0.0

    return dot / (mag_a * mag_b)


# ── STEP 4: FETCH FROM API ────────────────────────────────────────────────────
def fetch_verse(chapter: int, verse: int) -> dict | None:
    """Fetch a verse from bhagavadgitaapi.in. Returns None on failure."""
    url = f"{API_BASE}/{chapter}/{verse}"
    try:
        response = requests.get(url, timeout=10, headers={"User-Agent": "SadhakAI-GitaEval/1.0"})
        if response.status_code == 200:
            return response.json()
        else:
            print(f"  ⚠  API returned {response.status_code} for {chapter}.{verse}")
            return None
    except Exception as e:
        print(f"  ✗  Network error for {chapter}.{verse}: {e}")
        return None


# ── STEP 5: MAIN PIPELINE ─────────────────────────────────────────────────────
def run():
    print("=" * 60)
    print("  SadhakAI Gita-Eval — Scripture Validation Tool")
    print("=" * 60)

    # Load CSV
    try:
        df = pd.read_csv(CSV_PATH)
    except FileNotFoundError:
        print(f"\n✗  Could not find '{CSV_PATH}'. Make sure it's in the same folder as this script.\n")
        return

    print(f"\n✔  Loaded {len(df)} verses from {CSV_PATH}\n")

    total         = len(df)
    clean_count   = 0
    anomaly_count = 0
    api_fail_count = 0

    anomalies      = []
    proposed_patches = []

    for idx, row in df.iterrows():
        chapter   = int(row["chapter"])
        verse_num = int(row["verse_num"])
        ref_id    = row.get("ref_id", f"{chapter}.{verse_num}")

        print(f"  Checking {ref_id} ({idx + 1}/{total})...", end=" ")

        # ── Fetch from API
        api_data = fetch_verse(chapter, verse_num)

        if api_data is None:
            api_fail_count += 1
            print("SKIP (API unavailable)")
            continue

        issues      = []
        patch_entry = {"id": row["id"], "ref_id": str(ref_id)}
        has_patch   = False

        # ── Sanskrit check
        csv_sanskrit = str(row.get("sanskrit", ""))
        api_sanskrit = api_data.get("slok", "")
        skt_score    = sanskrit_similarity(csv_sanskrit, api_sanskrit)

        if skt_score < SANSKRIT_THRESHOLD:
            issues.append({
                "field"          : "sanskrit",
                "issue"          : "Sanskrit text mismatch (possible typo or sandhi error)",
                "similarity_score": round(skt_score, 4),
                "csv_value"      : csv_sanskrit,
                "api_value"      : api_sanskrit,
            })
            patch_entry["sanskrit"] = api_sanskrit
            has_patch = True

        # ── Transliteration check (optional secondary check)
        csv_translit = str(row.get("transliteration", ""))
        api_translit = api_data.get("transliteration", "")
        translit_score = sanskrit_similarity(csv_translit, api_translit)

        if translit_score < SANSKRIT_THRESHOLD:
            issues.append({
                "field"           : "transliteration",
                "issue"           : "Transliteration mismatch",
                "similarity_score": round(translit_score, 4),
                "csv_value"       : csv_translit,
                "api_value"       : api_translit,
            })
            patch_entry["transliteration"] = api_translit
            has_patch = True

        # ── English translation semantic check
        csv_translation = str(row.get("translation_en", ""))
        api_sivananda   = api_data.get("sivananda", {}).get("et", "")

        if csv_translation and api_sivananda:
            sem_score = tf_idf_cosine(csv_translation, api_sivananda)
            if sem_score < 0.30:   # low word-overlap signals semantic drift
                issues.append({
                    "field"           : "translation_en",
                    "issue"           : "English translation may carry different meaning",
                    "similarity_score": round(sem_score, 4),
                    "csv_value"       : csv_translation,
                    "api_sivananda"   : api_sivananda,
                })
                patch_entry["translation_en"] = api_sivananda
                has_patch = True
        elif not csv_translation and api_sivananda:
            issues.append({
                "field"  : "translation_en",
                "issue"  : "Missing English translation in database",
                "csv_value" : "",
                "api_sivananda": api_sivananda,
            })
            patch_entry["translation_en"] = api_sivananda
            has_patch = True

        # ── Tally
        if issues:
            anomaly_count += 1
            anomalies.append({
                "id"     : row["id"],
                "ref_id" : str(ref_id),
                "chapter": chapter,
                "verse"  : verse_num,
                "issues" : issues,
            })
            if has_patch:
                proposed_patches.append(patch_entry)
            print(f"⚠  {len(issues)} issue(s) flagged")
        else:
            clean_count += 1
            print("✔  Clean")

        time.sleep(REQUEST_DELAY)

    # ── STEP 6: WRITE OUTPUTS ─────────────────────────────────────────────────

    report = {
        "summary": {
            "total_verses_checked" : total,
            "api_fetch_failures"   : api_fail_count,
            "verses_evaluated"     : total - api_fail_count,
            "clean_verses"         : clean_count,
            "anomalies_found"      : anomaly_count,
            "anomaly_rate_percent" : round(anomaly_count / max(total - api_fail_count, 1) * 100, 2),
        },
        "anomalies": anomalies,
    }

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    with open(PATCHES_PATH, "w", encoding="utf-8") as f:
        json.dump(proposed_patches, f, ensure_ascii=False, indent=2)

    # ── PRINT SUMMARY ─────────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  VALIDATION COMPLETE")
    print("=" * 60)
    print(f"  Total verses  : {total}")
    print(f"  API failures  : {api_fail_count}")
    print(f"  Evaluated     : {total - api_fail_count}")
    print(f"  ✔  Clean      : {clean_count}")
    print(f"  ⚠  Anomalies  : {anomaly_count}")
    print(f"\n  Reports saved:")
    print(f"    → {REPORT_PATH}")
    print(f"    → {PATCHES_PATH}")
    print("=" * 60)


if __name__ == "__main__":
    run()