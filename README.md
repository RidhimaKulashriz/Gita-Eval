# Gita-Eval

Scripture Verse Validation Tool — SadhakAI Engineering Intern Project

## Overview

Gita-Eval is an automated data integrity and quality assurance pipeline built for SadhakAI. SadhakAI serves canonical Hindu scriptures to users daily and enforces a strict policy of never generating sacred texts via LLMs. All verses must originate from a verified PostgreSQL database. This tool validates that database against an authoritative public scripture API to catch typos, transliteration errors, formatting corruption, and semantic drift in English translations before they reach mobile users.

## What It Does

The script loads a CSV export of the SadhakAI verse database, fetches the corresponding record from a live authoritative scripture API for each verse, normalizes both texts, and runs two types of checks. First, it computes character-level similarity between the Sanskrit and transliteration fields to catch spelling or sandhi errors. Second, it checks the English translation for semantic alignment using TF-IDF cosine similarity. Any verse that falls below the defined thresholds is flagged as an anomaly. At the end of the run, it produces two output files: a detailed report and a proposed patch file ready for database import.

## Project Pipeline

```
Load verses_sample_gita.csv
        |
        v
Iterate rows and call vedicscriptures.github.io/slok/{chapter}/{verse}
        |
        v
Normalize strings (strip punctuation, Devanagari numerals, line breaks)
        |
        v
Sanskrit Levenshtein Similarity check (threshold 92%)
        |
        v
English Translation Semantic check (TF-IDF cosine similarity)
        |
        v
Write report.json and proposed_patches.json
```

## Input

The script expects a file named `verses_sample_gita.csv` in the same directory. The CSV must contain the following columns:

| Column | Description |
|---|---|
| id | Database UUID |
| source_type | Book identifier (e.g. gita) |
| ref_id | Standard reference (e.g. 2.47) |
| chapter | Chapter number |
| verse_num | Verse number |
| sanskrit | Sanskrit text in Devanagari |
| transliteration | Roman transliteration (IAST) |
| word_meaning | Word-by-word breakdown |
| translation_en | English translation |
| translation_hi | Hindi translation |

## Authoritative Source

The script queries the Vedic Scriptures GitHub API:

```
GET https://vedicscriptures.github.io/slok/{chapter}/{verse}
```

This API returns the Sanskrit text, transliteration, and scholarly translations including Swami Sivananda and Swami Chinmayananda, which serve as the reference for comparison.

Note: The original spec referenced bhagavadgitaapi.in, but that domain is no longer active (it is listed for sale as of May 2026). The Vedic Scriptures API returns an identical JSON structure and was used as the working replacement.

## Validation Rules

Sanskrit and Transliteration: Flagged if normalized character-level similarity falls below 92 percent using Python's SequenceMatcher.

English Translation: Flagged if TF-IDF cosine similarity against the Sivananda translation falls below 0.30, indicating possible semantic drift or a missing translation.

## Outputs

report.json contains the full validation summary including total verses checked, clean count, anomaly count, anomaly rate, and a detailed breakdown of every flagged verse with field names, issue descriptions, similarity scores, and the differing values from the CSV and API.

proposed_patches.json contains corrected values for every flagged row in the same schema as the database table, so the engineering team can review and directly import the fixes.

## Setup and Usage

Install dependencies:

```
pip install pandas requests python-Levenshtein
```

Place `verses_sample_gita.csv` in the same folder as `gita_eval.py` and run:

```
python gita_eval.py
```

The script processes all 100 verses with a 250ms delay between API calls to avoid overwhelming the server. Output files are written to the same directory.

## Results on Sample Data

Running the tool against the 100-verse sample produced the following results:

| Metric | Value |
|---|---|
| Total verses checked | 100 |
| API failures | 0 |
| Clean verses | 94 |
| Anomalies flagged | 6 |
| Anomaly rate | 6% |

Flagged verses: 1.10, 1.19, 1.20, 1.21, 1.44, 2.25

## Tech Stack

Python 3.12, pandas, requests, Python SequenceMatcher (difflib), TF-IDF cosine similarity (custom implementation, no external ML libraries required)

## About SadhakAI

SadhakAI is a premium daily spiritual companion app that delivers authentic scripture wisdom and AI-grounded guru chat to seekers worldwide. Its North Star is that every new user should, within 60 seconds of opening the app, feel that it is calm, authentic, and worth coming back to tomorrow.
