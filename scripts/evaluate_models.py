#!/usr/bin/env python3
"""Scores every bench/results/<tag>/raw.jsonl against the Bengali-script references.

    python3 scripts/evaluate_models.py            # all tags
    python3 scripts/evaluate_models.py TAG...     # the CSV then holds only these

Writes bench/results/comparison.csv, and per tag: clips.csv (per-clip scores),
english_words.csv (what happened to each reference English word), banglish.jsonl
(output of the app's own romanizer and cleanup, for reading, not scored).

Rules
- Text is NFC, lower case, punctuation and symbols dropped, ’ treated as '.
- Every reference clip counts. Empty, failed or absent output = all words deleted.
- WER/CER are strict: a right word in the wrong script is an error.
  wer_script_tolerant forgives only English words judged "phonetic" below.
- wer_bengali_only_ref_fixed leaves out reference words that are not in the audio
  (bench/data/reference_unspoken_start.json). It never replaces the strict score.
- Confidence intervals: 95%, bootstrap over clips. With 20 clips they are wide.
- P95 is nearest-rank: with 20 clips, the 19th slowest-ranked clip.

Each Latin-script word in the reference gets one label:
  correct   the same word in Latin letters
  phonetic  written in Bengali letters, and sounds like the word
  wrong     something else is written in that place (a Bengali translation counts here)
  missing   nothing is written in that place
"Sounds like": Bengali letters and the word's pronunciation are turned into the same
coarse sound classes and compared by edit distance. Pronunciations are in
bench/data/en_pronunciations.tsv. Check the labels by eye in english_words.csv.
"""
import csv, json, random, re, statistics, subprocess, sys, unicodedata
from pathlib import Path
from local_paths import need

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "bench/results"
PHONETIC = 0.60      # minimum sound similarity for "phonetic"
LATIN = re.compile(r"[a-z]")

def norm(s):
    s = unicodedata.normalize("NFC", s).lower().replace("’", "'").replace("‘", "'")
    s = "".join(c if c == "'" else " " if unicodedata.category(c)[0] in "PS" else "" if unicodedata.category(c) == "Cf" else c for c in s)
    return [w for w in (w.strip("'") for w in s.split()) if w]

# ---------- sound classes ----------
CONS = {**dict.fromkeys("কখ", "k"), **dict.fromkeys("গঘ", "g"), "ঙ": "N", "ং": "N", **dict.fromkeys("চছ", "c"), **dict.fromkeys("জঝয", "j"),
        "ঞ": "n", **dict.fromkeys("টঠতথৎ", "t"), **dict.fromkeys("ডঢদধ", "d"), **dict.fromkeys("ণন", "n"), "প": "p", "ফ": "f",
        "ব": "b", "ভ": "v", "ম": "m", "র": "r", "ল": "l", **dict.fromkeys("শষ", "S"), "স": "s", "হ": "h"}
VOW = {**dict.fromkeys("অা" "আ", "a"), **dict.fromkeys("ইঈিী", "i"), **dict.fromkeys("উঊুূ", "u"), **dict.fromkeys("এেঐৈ", "e"), **dict.fromkeys("ওোঔৌ", "o")}
ARPA = {"AA": "a", "AE": "a", "AH": "a", "AO": "o", "AW": "au", "AY": "ai", "EH": "e", "ER": "ar", "EY": "e", "IH": "i", "IY": "i", "OW": "o",
        "OY": "oi", "UH": "u", "UW": "u", "B": "b", "CH": "c", "D": "d", "DH": "d", "F": "f", "G": "g", "HH": "h", "JH": "j", "K": "k", "L": "l",
        "M": "m", "N": "n", "NG": "N", "P": "p", "R": "r", "S": "s", "SH": "S", "T": "t", "TH": "t", "V": "v", "W": "w", "Y": "y", "Z": "j", "ZH": "j"}
VOWELS = set("aeiou")
CLOSE = [set("sS"), set("sj"), set("Sc"), set("cj"), set("bv"), set("vw"), set("bw"), set("pf"), set("td"), set("nN"), set("uw"), set("iy"), set("ow"), set("jy"), set("rl"), set("gN")]

def sound_bn(w):
    w = unicodedata.normalize("NFC", w); out = []   # NFC keeps ো whole and leaves ড় as ড + nukta
    for i, c in enumerate(w):
        if c == "়": # nukta: ড় ঢ় -> r, য় -> y
            if out: out[-1] = {"d": "r", "j": "y"}.get(out[-1], out[-1])
        elif c in CONS:
            # inherent vowel is left out: it is often silent, and vowels are cheap below
            if c == "য" and i and w[i-1] == "্": out.append("a")
            else: out.append(CONS[c])
        elif c in VOW: out.append(VOW[c])
        elif LATIN.match(c): out.append(c)
    return "".join(out)

def sound_cost(a, b):
    if a == b: return 0.0
    if a in VOWELS and b in VOWELS: return 0.3
    return 0.35 if any(a in s and b in s for s in CLOSE) else 1.0

def sound_sim(a, b):
    if not a or not b: return 0.0
    gap = lambda c: 0.35 if c in VOWELS else 0.6 if c in "rhyw" else 1.0
    d = [[0.0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i, c in enumerate(a, 1): d[i][0] = d[i-1][0] + gap(c)
    for j, c in enumerate(b, 1): d[0][j] = d[0][j-1] + gap(c)
    for i, x in enumerate(a, 1):
        for j, y in enumerate(b, 1):
            d[i][j] = min(d[i-1][j] + gap(x), d[i][j-1] + gap(y), d[i-1][j-1] + sound_cost(x, y))
    return 1 - d[-1][-1] / max(d[-1][0], d[0][-1])

PRON = {}
for line in open(ROOT / "bench/data/en_pronunciations.tsv", encoding="utf-8"):
    if line.strip() and not line.startswith("#"):
        w, p = line.rstrip("\n").split("\t"); PRON[w] = ["".join(ARPA[x] for x in v.split()) for v in p.split("|")]

def english_sim(ref_words, hyp_words):
    """Best similarity between the sound of 1-2 English words and 1-2 output words."""
    sounds = [""]
    for w in ref_words: sounds = [s + p for s in sounds for p in PRON[w]]
    h = "".join(sound_bn(x) for x in hyp_words)
    return max(sound_sim(s, h) for s in sounds)

# ---------- alignment ----------
def edits(r, h):
    """Plain Levenshtein: (substitutions, deletions, insertions)."""
    prev = [(j, 0, 0, j) for j in range(len(h) + 1)]
    for i, a in enumerate(r, 1):
        cur = [(i, 0, i, 0)]
        for j, b in enumerate(h, 1):
            x, y, z = prev[j-1], prev[j], cur[-1]
            cur.append(min((x[0] + (a != b), x[1] + (a != b), x[2], x[3]), (y[0] + 1, y[1], y[2] + 1, y[3]), (z[0] + 1, z[1], z[2], z[3] + 1)))
        prev = cur
    return prev[-1][1:]

def align(r, h):
    """Similarity-based alignment that can join two words on either side
    ("collect it" = ক্লেক্টইট, "doesn't" = ডাজ নট). Returns [(ref idxs, hyp idxs)]."""
    def sub(ri, hj):
        rw, hw = [r[k] for k in ri], [h[k] for k in hj]
        if len(rw) == len(hw) == 1 and rw == hw: return 0.0
        en = [bool(LATIN.search(w)) for w in rw]
        if all(en):
            s = english_sim(rw, hw)
            # joining two reference words must beat either one alone, or a lost word would be hidden
            if len(rw) == 2 and s <= max(english_sim([x], hw) for x in rw): return 9.0
        elif any(en): return 9.0
        else:
            s = sound_sim("".join(map(sound_bn, rw)), "".join(map(sound_bn, hw)))
        # joining costs a little, so it only happens when it clearly fits
        return (1 - s) * 1.3 + 0.02 + 0.15 * (len(rw) + len(hw) - 2)
    n, m = len(r), len(h); INF = 1e9
    D = [[INF] * (m + 1) for _ in range(n + 1)]; B = [[None] * (m + 1) for _ in range(n + 1)]; D[0][0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            for di, dj in ((1, 0), (0, 1), (1, 1), (2, 1), (1, 2)):
                if i < di or j < dj: continue
                ri, hj = range(i - di, i), range(j - dj, j)
                c = D[i-di][j-dj] + (0.7 if not (di and dj) else sub(ri, hj))
                if c < D[i][j] - 1e-9: D[i][j], B[i][j] = c, (di, dj)
    out, i, j = [], n, m
    while i or j:
        di, dj = B[i][j]; out.append((list(range(i - di, i)), list(range(j - dj, j)))); i -= di; j -= dj
    return out[::-1]

def english_labels(r, h, pairs):
    rows = []
    for ri, hj in pairs:
        for k in ri:
            if not LATIN.search(r[k]): continue
            got = [h[x] for x in hj]
            s = english_sim([r[x] for x in ri], got) if got and all(LATIN.search(r[x]) for x in ri) else 0.0
            if not got: lab = "missing"
            elif r[k] in got: lab = "correct"
            elif any(LATIN.search(g) for g in got): lab = "wrong"
            else: lab = "phonetic" if s >= PHONETIC else "wrong"
            rows.append({"word": r[k], "label": lab, "output": " ".join(got), "similarity": round(s, 2)})
    return rows

def repetition(h, r):
    """A 1-5 word phrase said 3+ times in a row (2+ for 4-5 words), when the reference has no such run."""
    def run(ws):
        for n in range(1, 6):
            need = 3 if n <= 3 else 2
            for i in range(len(ws) - n * need + 1):
                if all(ws[i:i+n] == ws[i+k*n:i+(k+1)*n] for k in range(need)): return " ".join(ws[i:i+n])
        return ""
    return run(h) if not run(r) else ""

def ci(rows, num, den, n=2000):
    rng = random.Random(1); v = []
    for _ in range(n):
        s = [rng.choice(rows) for _ in rows]; v.append(100 * sum(x[num] for x in s) / sum(x[den] for x in s))
    v.sort(); return f"{v[int(.025*n)]:.0f}-{v[int(.975*n)]:.0f}"

def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)

def main():
    cfg = json.load(open(ROOT / "bench/config.json"))
    refs = dict(l.split("\t")[:2] for l in open(need(ROOT / cfg["clips"]["reference"]), encoding="utf-8").read().splitlines()[1:] if l)
    unknown = {w for t in refs.values() for w in norm(t) if LATIN.search(w)} - set(PRON)
    if unknown: sys.exit(f"Add these words to bench/data/en_pronunciations.tsv first: {sorted(unknown)}")
    tags = sys.argv[1:] or [m["tag"] for m in cfg["models"] if (RES / m["tag"] / "raw.jsonl").exists()]
    cut = json.load(open(ROOT / "bench/data/reference_unspoken_start.json"))
    table = []
    for tag in tags:
        d = RES / tag; summ = json.load(open(d / "summary.json"))
        hyp = {e["id"]: e for e in map(json.loads, open(d / "raw.jsonl", encoding="utf-8"))}
        clips, words = [], []
        for cid, ref in refs.items():
            e = hyp.get(cid, {"raw": ""}); r, h = norm(ref), norm(e["raw"])
            s, dl, ins = edits(r, h); cs, cd, cin = edits(" ".join(r), " ".join(h)); pairs = align(r, h)
            en = english_labels(r, h, pairs); words += [{"id": cid, **x} for x in en]
            # words missing at either end, from the alignment
            lead = tail = 0
            for ri, hj in pairs:
                if hj: break
                lead += len(ri)
            for ri, hj in reversed(pairs):
                if hj: break
                tail += len(ri)
            ph = sum(x["label"] == "phonetic" for x in en)
            # Tolerant score: swap each phonetic English word for what the model wrote, then score again.
            ok = {id(p) for p in pairs if p[1] and all(LATIN.search(r[k]) for k in p[0]) and not any(LATIN.search(h[k]) for k in p[1])
                  and english_sim([r[k] for k in p[0]], [h[k] for k in p[1]]) >= PHONETIC}
            h2 = []
            for p in pairs: h2 += [r[k] for k in p[0]] if id(p) in ok else [h[k] for k in p[1]]
            group = next(g for g, rx in cfg["groups"].items() if re.search(rx, cid))
            clips.append({"id": cid, "group": group, "ref_words": len(r), "hyp_words": len(h), "errors": s + dl + ins, "sub": s, "del": dl, "ins": ins,
                          "fixed_char_errors": sum(edits(" ".join(r[cut.get(cid, 0):]), " ".join(h))), "fixed_ref_chars": len(" ".join(r[cut.get(cid, 0):])),
                          "suspect_reference": int(cid in cut), "fixed_errors": sum(edits(r[cut.get(cid, 0):], h)), "fixed_ref_words": len(r) - cut.get(cid, 0),
                          "tolerant_errors": sum(edits(r, h2)), "ref_chars": len(" ".join(r)), "char_errors": cs + cd + cin,
                          "empty": int(not h), "failed": int(bool(e.get("error"))), "token_limit_hit": int(bool(e.get("token_limit_hit"))),
                          "start_words_missing": lead if h else 0, "end_words_missing": tail if h else 0,
                          "truncated": int(bool(h) and (tail >= 3 or (bool(e.get("token_limit_hit")) and e.get("decode_calls", 1) == 1))),
                          "start_dropped": int(bool(h) and lead >= 3), "repetition": repetition(h, r),
                          "too_long": int(len(h) > 1.5 * len(r) + 2), "phonetic_english": ph,
                          "wall_s": e.get("wall_s"), "rtf": e.get("rtf"), "language": e.get("language"), "reference": ref, "raw": e["raw"]})
        rom = subprocess.run([str(ROOT / ".build/release/asr-bench"), "romanize"], input="".join(re.sub(r"\s+", " ", c["raw"]) + "\n" for c in clips),
                             capture_output=True, text=True, check=True).stdout.split("\n")
        with open(d / "banglish.jsonl", "w", encoding="utf-8") as f:
            for c, b in zip(clips, rom): f.write(json.dumps({"id": c["id"], "banglish": b}, ensure_ascii=False) + "\n")
        write(d / "clips.csv", clips)
        if words: write(d / "english_words.csv", words)
        pct = lambda rows, a, b: round(100 * sum(x[a] for x in rows) / sum(x[b] for x in rows), 1)
        mixed, bn = ([c for c in clips if c["group"] == g] for g in ("code_mixed", "bengali_only"))
        good = [c for c in clips if not c["suspect_reference"]]; gbn = [c for c in good if c["group"] == "bengali_only"]
        gt = sorted(c["wall_s"] for c in good if c["wall_s"]); grt = sorted(c["rtf"] for c in good if c["rtf"])
        t = sorted(c["wall_s"] for c in clips if c["wall_s"]); rt = sorted(c["rtf"] for c in clips if c["rtf"])
        p95 = lambda v: v[-(-95 * len(v) // 100) - 1] if v else None
        n = lambda l: sum(w["label"] == l for w in words); f2 = lambda v: None if v is None else round(v, 2)
        table.append({"tag": tag, "runtime": summ["model_config"]["runtime"], "language_mode": summ["model_config"]["language"],
            "wer": pct(clips, "errors", "ref_words"), "wer_ci95": ci(clips, "errors", "ref_words"), "wer_errors": sum(c["errors"] for c in clips), "wer_ref_words": sum(c["ref_words"] for c in clips),
            "cer": pct(clips, "char_errors", "ref_chars"), "wer_code_mixed": pct(mixed, "errors", "ref_words"), "cer_code_mixed": pct(mixed, "char_errors", "ref_chars"),
            "wer_code_mixed_script_tolerant": pct(mixed, "tolerant_errors", "ref_words"),
            "wer_bengali_only": pct(bn, "errors", "ref_words"), "cer_bengali_only": pct(bn, "char_errors", "ref_chars"),
            "wer_bengali_only_ref_fixed": pct(bn, "fixed_errors", "fixed_ref_words"), "wer_script_tolerant": pct(clips, "tolerant_errors", "ref_words"),
            "english_ref_words": len(words), "english_correct_latin": n("correct"), "english_phonetic_bengali": n("phonetic"), "english_wrong": n("wrong"), "english_missing": n("missing"),
            "clips": len(clips), "empty": sum(c["empty"] for c in clips), "failed": sum(c["failed"] for c in clips), "truncated": sum(c["truncated"] for c in clips), "start_dropped": sum(c["start_dropped"] for c in clips),
            "token_limit_hit": sum(c["token_limit_hit"] for c in clips), "repetition": sum(bool(c["repetition"]) for c in clips), "too_long": sum(c["too_long"] for c in clips),
            "median_s": f2(statistics.median(t)) if t else None, "p95_s": f2(p95(t)), "median_rtf": f2(statistics.median(rt)) if rt else None, "p95_rtf": f2(p95(rt)),
            "load_first_s": f2(summ["load_first_s"]), "load_second_s": f2(summ["load_second_s"]), "peak_footprint_mb": f2(summ["peak_footprint_mb"]), "peak_rss_mb": f2(summ["peak_rss_mb"]),
            "mps_driver_mb": f2(summ.get("mps_driver_mb")), "swap_growth_mb": round(summ["swap_after_mb"] - summ["swap_before_mb"]),
            # reference words that are not in the audio left out (20 clips)
            "wer_ref_fixed": pct(clips, "fixed_errors", "fixed_ref_words"), "cer_ref_fixed": pct(clips, "fixed_char_errors", "fixed_ref_chars"),
            "cer_bengali_only_ref_fixed": pct(bn, "fixed_char_errors", "fixed_ref_chars"),
            # the 5 clips with suspect references dropped altogether (15 clips). English counts do not change: all are in the mixed clips.
            "excl5_clips": len(good), "excl5_wer": pct(good, "errors", "ref_words"), "excl5_wer_ci95": ci(good, "errors", "ref_words"), "excl5_cer": pct(good, "char_errors", "ref_chars"),
            "excl5_wer_script_tolerant": pct(good, "tolerant_errors", "ref_words"), "excl5_wer_bengali_only": pct(gbn, "errors", "ref_words"), "excl5_cer_bengali_only": pct(gbn, "char_errors", "ref_chars"),
            "excl5_empty": sum(c["empty"] for c in good), "excl5_truncated": sum(c["truncated"] for c in good), "excl5_repetition": sum(bool(c["repetition"]) for c in good),
            "excl5_median_s": f2(statistics.median(gt)) if gt else None, "excl5_p95_s": f2(p95(gt)), "excl5_median_rtf": f2(statistics.median(grt)) if grt else None})
    table.sort(key=lambda x: x["wer"]); write(RES / "comparison.csv", table)
    print(f"{'tag':40s} {'WER':>5s} {'95% CI':>7s} {'CER':>5s} {'mixed':>6s} {'tolerant':>8s} {'bn':>5s} {'bnfix':>5s}  EN ok/phon/wrong/miss  trunc start rep  med_s p95_s  rtf")
    for x in table:
        print(f"{x['tag']:40s} {x['wer']:5.1f} {x['wer_ci95']:>7s} {x['cer']:5.1f} {x['wer_code_mixed']:6.1f} {x['wer_code_mixed_script_tolerant']:8.1f} {x['wer_bengali_only']:5.1f} {x['wer_bengali_only_ref_fixed']:5.1f}  "
              f"{x['english_correct_latin']}/{x['english_phonetic_bengali']}/{x['english_wrong']}/{x['english_missing']} of {x['english_ref_words']:<8d}  {x['truncated']:4d} {x['start_dropped']:5d} {x['repetition']:3d}  {x['median_s']} {x['p95_s']} {x['median_rtf']}")

if __name__ == "__main__":
    main()
