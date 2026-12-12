#!/usr/bin/env python3
"""Suggests which dev clips to review first: 10 at random, then up to 15 difficult ones. Seed 42.

    python3 scripts/banspeech/pick_review.py      # after evaluate.py. Writes bench/banspeech/review_first_dev.tsv

The random ten show how good an ordinary reference is. Only those can be used to estimate how many
references are wrong: the difficult ones are chosen because something looks off.
"""
import csv, json, random
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; B = ROOT / "bench/banspeech"
C = json.load(open(B / "results/dev/dashboard.json", encoding="utf-8"))["clips"]; rng = random.Random(42); out = {}
for domain, n in (("drama_series", 4), ("celebrity_interview", 3), ("class_lecture", 1), ("political_talkshow", 1), ("television_news", 1)):
    for c in sorted(rng.sample([c for c in C if c["domain"] == domain], n), key=lambda c: c["id"]): out[c["id"]] = "random sample"
long = [c for c in C if len(c["reference_normalized"].split()) >= 5]; err = lambda c: [m["wer_normalized"] for t, m in c["models"].items() if t != "tugstugi_pause"]
def add(n, why, pool, key):
    for c in sorted(pool, key=key, reverse=True):
        if n and c["id"] not in out: out[c["id"]] = why; n -= 1
add(1, "clearest suspected reference error", [c for c in C if c["id"] == "bs_talkshow_d11"], lambda c: 0)   # added by hand: one word, so the ranking below misses it
add(6, "models agree against the reference", [c for c in C if c["evidence_weight"] >= 2], lambda c: (c["evidence_weight"], min(err(c))))
add(3, "models disagree most with each other", long, lambda c: c.get("disagreement", 0))
add(2, "highest error in every model", long, lambda c: min(err(c)))
add(3, "English words the models handle differently", [c for c in C if sum(e[2] != "loanword" for e in c["english_in_reference"]) >= 2],
    lambda c: max(x := [sum(e[1] in ("wrong", "missing") for e in m["english"]) for m in c["models"].values()]) - min(x))
with open(B / "review_first_dev.tsv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, delimiter="\t"); w.writerow(["id", "why"]); w.writerows(out.items())
for k, v in out.items(): print(k, "|", v)
