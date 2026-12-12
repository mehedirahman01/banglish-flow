#!/usr/bin/env python3
"""Builds the BanSpeech evaluation set: 150 development + 50 holdout clips. Seed 42.

    ~/BanglishModels/.dataenv/bin/python scripts/banspeech/prepare.py

Downloads five of the thirteen domain files (about 290 MB, pinned revision and checksum) to
$BANGLISH_DATA_DIR/banspeech (default ~/BanglishModels/.datasets/banspeech), then writes to testset/banspeech/:
  manifest_dev.tsv, manifest_holdout.tsv   one row per clip
  audio_dev/, audio_holdout/               16 kHz mono WAV, samples unchanged (not in Git)
  exclusions.tsv                           every clip ruled out, and why
  pool.json                                how many clips were available and picked, per source
Running it again gives the same clips. No model output is read here.
"""
import csv, hashlib, io, json, os, random, re, subprocess, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np, pyarrow.parquet as pq, soundfile as sf
sys.path.insert(0, str(Path(__file__).resolve().parent))
from textnorm import normalized, strict
from english import english_tokens
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from local_paths import DATA_DIR

ROOT = Path(__file__).resolve().parents[2]
OUT, CACHE = ROOT / "testset/banspeech", DATA_DIR / "banspeech"
REVISION = "8d45376b583245a19f13000ea371c54657d4ad66"
SEED = 42
# domain: (file, sha256, development clips, holdout clips, short name)
DOMAINS = {
    "drama_series": ("drama_series-00000-of-00001-7eeecfefa8f39d23", "df85fbc935b2af5adad0e72f817ec4ae38249278c85a986b274a4d213c2327b9", 60, 20, "drama"),
    "celebrity_interview": ("celebrity_interview-00000-of-00001-17e2d1c274b2e140", "17fdfc2f13fb70de8afb460749df3e2b7065c18c74b15536524065fbde9b2c37", 45, 15, "interview"),
    "class_lecture": ("class_lecture-00000-of-00001-03a7b7defbd57c0c", "eccaacd2e0a74728efce3fd2108df9cb16d4e4043a4c88995d458b7faf77f116", 23, 7, "lecture"),
    "political_talkshow": ("political_talkshow-00000-of-00001-90370e9116ff7de7", "840adbd288457a78aaa97b6fdf74e5831e28b362bfa43e245ee208f21147886a", 15, 5, "talkshow"),
    "television_news": ("television_news-00000-of-00001-c3a31626a779b4ec", "85a842f8ddc8364955b966145be5feb8ae95fee723770bd5faa463d753c3cdd3", 7, 3, "news"),
}
# Seconds, and the share of clips wanted from each band. Picking purely at random would give
# mostly 1-2 second fragments; dictation is longer. Fixed before any model was run.
BANDS = [(0, 2, .25), (2, 5, .35), (5, 10, .25), (10, 30.01, .15)]
CONTAMINATED = {"talkshow_banglavision_37_d": "source is in tugstugi's published training data (pseudo3/ATN-talkshow-Ssh4cSSB2Uo and 54GZlZkIQUU)"}

def fetch(name, sha):
    p = CACHE / f"{name}.parquet"
    if not p.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sSfL", "-o", f"{p}.part", f"https://huggingface.co/datasets/SUST-CSE-Speech/banspeech/resolve/{REVISION}/data/{name}.parquet"], check=True)
        os.rename(f"{p}.part", p)
    if hashlib.sha256(p.read_bytes()).hexdigest() != sha: sys.exit(f"Checksum mismatch: {p}")
    return pq.read_table(p).to_pylist()

db = lambda x: float(20 * np.log10(np.sqrt(np.mean((x / 32768.0) ** 2)) + 1e-9))

def audio_stats(x):
    f = [db(x[i:i+400].astype(float)) for i in range(0, max(1, len(x) - 399), 160)]
    lo, hi = np.percentile(f, 10), np.percentile(f, 95)
    quiet, best = 0, 0
    for v in f: quiet = quiet + 1 if v < hi - 25 else 0; best = max(best, quiet)
    edge = lambda y: db(y.astype(float)) > hi - 12
    return dict(level_db=round(hi, 1), floor_db=round(lo, 1), range_db=round(hi - lo, 1), longest_quiet_s=round(best / 100, 2),
                clipped=float(np.mean(np.abs(x.astype(int)) >= 32700)), hard_start=edge(x[:480]), hard_end=edge(x[-480:]))

def quality_flags(text, dur, a):
    """Reasons to look at a clip by ear. From audio and text only. A flag never removes a clip."""
    w, fl = strict(text), []
    rate = len("".join(w)) / dur
    if rate > 22: fl.append("text_too_long_for_audio")
    if rate < 5: fl.append("text_too_short_for_audio")
    if a["range_db"] < 18: fl.append("background_noise_or_music")
    if a["clipped"] > 0.001: fl.append("clipped_audio")
    if a["hard_start"]: fl.append("cut_at_start")
    if a["hard_end"]: fl.append("cut_at_end")
    if re.search(r"\d", text): fl.append("digits_in_text")
    if re.search(r"[^\w\sঀ-৿]", text): fl.append("punctuation_in_text")
    if re.search(r"\s{2,}|^\s|\s$", text): fl.append("irregular_spacing")
    # ধরে ধরে is ordinary Bengali, so one word must be said three times, a phrase twice
    if any(all(w[i:i+n] == w[i+k*n:i+(k+1)*n] for k in range(1, t)) for n, t in ((1, 3), (2, 2), (3, 2), (4, 2), (5, 2)) for i in range(len(w) - t * n + 1)): fl.append("repeated_words_in_text")
    return fl

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rng, excluded, pool, rows = random.Random(SEED), [], {}, {"dev": [], "holdout": []}
    seen_text = set()
    for domain, (name, sha, n_dev, n_hold, short) in DOMAINS.items():
        ok, hashes = defaultdict(list), {}
        for r in fetch(name, sha):
            orig = r["file_path"].lstrip("/"); src, seg = re.match(r"(.+)_(\d+)\.wav$", os.path.basename(orig)).groups()
            why = None; data = r["audio"]["bytes"]
            x, sr = sf.read(io.BytesIO(data), dtype="int16"); dur = len(x) / sr; h = hashlib.sha256(x.tobytes()).hexdigest()
            if src in CONTAMINATED: why = "training overlap: " + CONTAMINATED[src]
            elif sr != 16000 or x.ndim != 1 or not len(x): why = "unexpected audio format"
            elif not strict(r["transcription"]): why = "empty transcript"
            elif np.abs(x.astype(int)).max() < 300: why = "silent audio"
            elif h in hashes: why = f"same audio as {hashes[h]}"
            elif dur > 30: why = "longer than 30 s, Whisper's window"
            hashes.setdefault(h, orig)
            if why: excluded.append((domain, orig, round(dur, 2), why)); continue
            ok[src].append(dict(orig=orig, src=src, seg=int(seg), dur=dur, x=x, text=r["transcription"], domain=domain))
        # One whole source per domain is the holdout. Drawn at random among sources big enough.
        order = sorted(ok); rng.shuffle(order)
        hold = next(s for s in order if len(ok[s]) >= 2 * n_hold and sum(len(ok[t]) for t in ok if t != s) >= 2 * n_dev)
        split = {"holdout": ([hold], n_hold), "dev": ([s for s in order if s != hold], n_dev)}
        for part, (sources, want) in split.items():
            quota = [int(want * b[2]) for b in BANDS]
            for k in sorted(range(4), key=lambda k: -(want * BANDS[k][2] % 1))[:want - sum(quota)]: quota[k] += 1
            bins = {(s, k): [] for s in sources for k in range(4)}
            for s in sources:
                for c in ok[s]: bins[s, next(k for k, b in enumerate(BANDS) if b[0] <= c["dur"] < b[1])].append(c)
                for k in range(4): rng.shuffle(bins[s, k])
            picked, per = [], Counter()
            def take(k):
                for s in sorted(sources, key=lambda s: (per[s], sources.index(s))):      # the source used least goes first
                    while bins[s, k]:
                        c = bins[s, k].pop(); key = " ".join(normalized(c["text"]))
                        if key in seen_text: excluded.append((domain, c["orig"], round(c["dur"], 2), "same transcript as a clip already picked")); continue
                        seen_text.add(key); per[s] += 1; picked.append(c); return True
                return False
            for k in (3, 2, 1, 0):
                for _ in range(quota[k]):
                    # an empty band is filled from the next shorter one, then the next longer one
                    if not any(take(j) for j in [*range(k, -1, -1), *range(k + 1, 4)]): sys.exit(f"Not enough clips: {domain} {part}")
            for s in sources:
                pool[s] = dict(domain=domain, split=part, available=len(ok[s]), picked=per[s])
            picked.sort(key=lambda c: (c["src"], c["seg"]))
            adir = OUT / f"audio_{part}"; adir.mkdir(exist_ok=True)
            for n, c in enumerate(picked, 1):
                cid = f"bs_{short}_{part[0]}{n:02d}"; sf.write(adir / f"{cid}.wav", c["x"], 16000, subtype="PCM_16")
                a = audio_stats(c["x"]); en = english_tokens(c["text"])
                rows[part].append(dict(id=cid, dataset_id=c["orig"], domain=domain, source_id=c["src"], segment=c["seg"], speaker_id="", duration_s=round(c["dur"], 2),
                    reference=c["text"], reference_normalized=" ".join(normalized(c["text"])), audio_path=f"testset/banspeech/audio_{part}/{cid}.wav",
                    english_tokens=len([e for e in en if e["kind"] != "loanword"]), loanword_tokens=len([e for e in en if e["kind"] == "loanword"]),
                    quality_flags=";".join(quality_flags(c["text"], c["dur"], a)), speech_rate_chars_s=round(len("".join(strict(c["text"]))) / c["dur"], 1),
                    level_db=a["level_db"], range_db=a["range_db"], longest_quiet_s=a["longest_quiet_s"], sha256=hashlib.sha256(c["x"].tobytes()).hexdigest()))
    for part, rs in rows.items():
        with open(OUT / f"manifest_{part}.tsv", "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, rs[0].keys(), delimiter="\t"); w.writeheader(); w.writerows(rs)
    with open(OUT / "exclusions.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t"); w.writerow(["domain", "dataset_id", "duration_s", "reason"]); w.writerows(excluded)
    json.dump(dict(dataset="SUST-CSE-Speech/banspeech", revision=REVISION, seed=SEED, bands=BANDS, sources=pool), open(OUT / "pool.json", "w"), indent=1, ensure_ascii=False)
    for part, rs in rows.items():
        d = sorted(r["duration_s"] for r in rs)
        print(part, len(rs), "clips", round(sum(d) / 60, 1), "min, median", d[len(d)//2], "s;", sum(len(strict(r["reference"])) for r in rs), "words;", dict(Counter(r["domain"] for r in rs)))
    print("excluded", Counter(e[3].split(":")[0] for e in excluded)); [print(" ", s, v) for s, v in pool.items()]

if __name__ == "__main__":
    main()
