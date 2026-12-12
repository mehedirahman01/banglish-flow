#!/usr/bin/env python3
"""Builds the 'joined' side test for pause splitting: 30 clips made from neighbouring BanSpeech segments.

    ~/BanglishModels/.dataenv/bin/python scripts/banspeech/make_joined.py

BanSpeech was cut at every 0.2 s silence, so its clips hold few real pauses. This puts 2-6 neighbouring
segments of one recording back together with a 0.4-1.2 s near-silent gap. The speech is real; the pauses are
artificial. Scored separately, never mixed into the main result. Development sources only, seed 42.
Half the clips are drawn at random, half at random among stretches whose transcript has an English word.
Some segments are also in the development set on their own.
"""
import csv, io, json, random, sys
from pathlib import Path
import numpy as np, soundfile as sf
sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import DOMAINS, OUT, SEED, fetch
from english import english_tokens
from textnorm import normalized
import re, os

PLAN = {"drama_series": 10, "celebrity_interview": 10, "class_lecture": 6, "political_talkshow": 4}
dev_sources = {s for s, v in json.load(open(OUT / "pool.json"))["sources"].items() if v["split"] == "dev"}
rng, nrng, rows = random.Random(SEED), np.random.default_rng(SEED), []
adir = OUT / "audio_joined"; adir.mkdir(exist_ok=True)
for domain, want in PLAN.items():
    seg = {}
    for r in fetch(*DOMAINS[domain][:2]):
        s, n = re.match(r"(.+)_(\d+)\.wav$", os.path.basename(r["file_path"])).groups()
        if s in dev_sources: seg[s, int(n)] = (sf.read(io.BytesIO(r["audio"]["bytes"]), dtype="int16")[0], r["transcription"], r["file_path"])
    stretches = []
    for (s, n) in sorted(seg):
        part, k, total = [], n, 0.0
        while (s, k) in seg and len(part) < 6 and total + len(seg[s, k][0]) / 16000 <= 20: part.append((s, k)); total += len(seg[s, k][0]) / 16000; k += 1
        if len(part) >= 2 and total >= 8: stretches.append(part)
    used = set()
    for need_english in [False] * (want - want // 2) + [True] * (want // 2):
        pool = [p for p in stretches if not used & set(p) and (not need_english or any(e["kind"] == "english" for x in p for e in english_tokens(seg[x][1])))]
        p = rng.choice(pool); used |= set(p); out, gaps = [], []
        for i, x in enumerate(p):
            if i: g = round(rng.uniform(.4, 1.2), 2); gaps.append(g); out.append(nrng.normal(0, 18, int(g * 16000)).astype("int16"))
            out.append(seg[x][0])
        x, text = np.concatenate(out), " ".join(" ".join(seg[y][1].split()) for y in p)
        cid = f"bs_joined_{len(rows)+1:02d}"; sf.write(adir / f"{cid}.wav", x, 16000, subtype="PCM_16"); en = english_tokens(text)
        rows.append(dict(id=cid, dataset_id=";".join(seg[y][2].lstrip("/") for y in p), domain=domain, source_id=p[0][0], duration_s=round(len(x) / 16000, 2), reference=text,
            reference_normalized=" ".join(normalized(text)), audio_path=f"testset/banspeech/audio_joined/{cid}.wav", gaps_s=";".join(map(str, gaps)), drawn_for_english=int(need_english),
            english_tokens=sum(e["kind"] != "loanword" for e in en), loanword_tokens=sum(e["kind"] == "loanword" for e in en), quality_flags="artificial_pauses"))
with open(OUT / "manifest_joined.tsv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, rows[0].keys(), delimiter="\t"); w.writeheader(); w.writerows(rows)
print(len(rows), "joined clips,", round(sum(r["duration_s"] for r in rows) / 60, 1), "min,", sum(r["english_tokens"] for r in rows), "English words")
