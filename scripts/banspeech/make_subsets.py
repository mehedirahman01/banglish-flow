#!/usr/bin/env python3
"""Writes the two small manifests that repeat existing clips. Run after prepare.py and the 20-clip set.

    python3 scripts/banspeech/make_subsets.py

  manifest_timing.tsv   20 development clips, run a second time to see how much speed varies
  manifest_mixed.tsv    the 10 synthetic Bangla-English clips, for the pause splitter
"""
import csv
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; OUT = ROOT / "testset/banspeech"
TIMING = """talkshow_d07 interview_d02 talkshow_d06 drama_d33 interview_d24 talkshow_d04 lecture_d05 drama_d41 drama_d39 drama_d19
talkshow_d03 interview_d04 drama_d31 interview_d06 drama_d40 interview_d16 talkshow_d14 drama_d01 interview_d36 interview_d26""".split()

def rows(p): return list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))
def write(name, rs):
    with open(OUT / name, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rs[0].keys(), delimiter="\t"); w.writeheader(); w.writerows(rs)
    print(name, len(rs), "clips")

if __name__ == "__main__":
    dev = {r["id"]: r for r in rows(OUT / "manifest_dev.tsv")}
    write("manifest_timing.tsv", [dev["bs_" + i] for i in TIMING])
    write("manifest_mixed.tsv", [dict(id=r["id"], reference=r["bangla"], audio_path=f"testset/smoke/audio/{r['id']}.wav")
                                 for r in rows(ROOT / "testset/smoke/reference.tsv") if r["id"].startswith("medibeng_")])
