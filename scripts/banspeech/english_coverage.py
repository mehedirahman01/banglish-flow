#!/usr/bin/env python3
"""Counts English words in the transcripts of the five whole domains (text only, no model output).

    ~/BanglishModels/.dataenv/bin/python scripts/banspeech/english_coverage.py

Writes bench/banspeech/english_coverage.csv. Estimate: it uses the word list bench/data/banspeech_english.tsv,
so unlisted words are missed. A "phrase" is three or more listed words in a row.
"""
import csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import DOMAINS, ROOT, fetch
from english import english_tokens
from textnorm import strict
rows = []
for d, v in DOMAINS.items():
    T = [r["transcription"] for r in fetch(*v[:2])]; E = [english_tokens(t) for t in T]; plain = [[e for e in x if e["kind"] != "loanword"] for x in E]
    run = lambda x: any({e["index"], e["index"] + 1, e["index"] + 2} <= {y["index"] for y in x} for e in x)
    n = sum(len(strict(t)) for t in T)
    rows.append(dict(domain=d, clips=len(T), words=n, clips_with_english=sum(map(bool, plain)), clips_with_english_or_loanword=sum(map(bool, E)), clips_with_two_or_more=sum(len(x) >= 2 for x in plain),
        clips_with_phrase=sum(map(run, plain)), clips_with_bengali_ending=sum(any(e["suffix"] for e in x) for x in plain), english_words=sum(map(len, plain)), loanwords=sum(map(len, E)) - sum(map(len, plain)), english_pct_of_words=round(100 * sum(map(len, plain)) / n, 1)))
t = {k: sum(r[k] for r in rows) for k in rows[0] if k not in ("domain", "english_pct_of_words")}; rows.append({"domain": "ALL", **t, "english_pct_of_words": round(100 * t["english_words"] / t["words"], 1)})
with open(ROOT / "bench/banspeech/english_coverage.csv", "w", newline="") as f: w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)
for r in rows: print(*r.values(), sep="\t")
