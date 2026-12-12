#!/usr/bin/env python3
"""Splits each model's strict word errors by cause. Run after evaluate_models.py.

    python3 scripts/attribute_errors.py

Method: take the causes away one at a time, in a fixed order, and score again each time.
The drop in errors is that cause's share, so the shares add up to the strict total.
  1 faulty reference, 5 confirmed clips   drop the unspoken opening words
  2 faulty reference, somoy_..00210       the same, for the later find (5 words)
  3 English in Bengali letters            "phonetic" words from evaluate_models.py count as right
  4 spelling and word splits              compare after fold() and allow joined or split words
  5 lost speech at the end                reference words missing after the last output word
  6 remaining                             treated as recognition errors
An error with two causes goes to the earlier one, so the order matters a little.

fold(), the spelling rule: ী=ি, ূ=ু (and ঈ=ই, ঊ=উ), ণ=ন, ষ=শ, য=জ (not য়), ৎ=ত, ং=ঙ, no ঁ,
and a final ো after a consonant is dropped (করবো=করব). স/শ, vowels such as ে/ি, and conjuncts are
NOT folded. Up to 3 words on one side may join into 1 on the other if the letters are then equal.

Writes bench/results/error_attribution.csv and error_attribution_remaining.csv.
"""
import csv, json, sys, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_models as e

MODELS = ["mozilla_coreml_int8ane_bn", "tugstugi_medium_hf_fp16_bn", "titu_conformer_nemo_cpu"]
CUT5 = {k: v for k, v in json.load(open(e.ROOT / "bench/data/reference_unspoken_start.json")).items() if k[0] != "_"}
CUT6 = {**CUT5, "somoy_tv_06_seg00210": 5}
MAP = str.maketrans({"ী": "ি", "ূ": "ু", "ঈ": "ই", "ঊ": "উ", "ণ": "ন", "ষ": "শ", "ৎ": "ত", "ং": "ঙ", "ঁ": None})

def fold(w):
    w = unicodedata.normalize("NFC", w).translate(MAP)
    w = "".join("জ" if c == "য" and w[i+1:i+2] != "়" and w[i-1:i] != "্" else c for i, c in enumerate(w))
    return w[:-1] if len(w) > 2 and w.endswith("ো") and "ক" <= w[-2] <= "হ" else w

def variant_align(r, h):
    """Edit distance on folded words; joins and splits are free. Returns (errors, [(ref words, hyp words, ok)])."""
    R, H = list(map(fold, r)), list(map(fold, h)); n, m = len(R), len(H)
    D = [[10**6] * (m + 1) for _ in range(n + 1)]; B = {}; D[0][0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            for di, dj in ((1, 1), (1, 0), (0, 1), (2, 1), (1, 2), (3, 1), (1, 3)):
                if i < di or j < dj: continue
                same = "".join(R[i-di:i]) == "".join(H[j-dj:j])
                if max(di, dj) > 1 and not same: continue
                c = D[i-di][j-dj] + (0 if same else 1)
                if c < D[i][j]: D[i][j], B[i, j] = c, (di, dj, same)
    out, i, j = [], n, m
    while i or j:
        di, dj, ok = B[i, j]; out.append((r[i-di:i], h[j-dj:j], ok)); i -= di; j -= dj
    return D[n][m], out[::-1]

def swap_english(r, h):
    out = []
    for ri, hj in e.align(r, h):
        R, H = [r[k] for k in ri], [h[k] for k in hj]
        good = R and H and all(map(e.LATIN.search, R)) and not any(map(e.LATIN.search, H)) and e.english_sim(R, H) >= e.PHONETIC
        out += R if good else H
    return out

def lost_end(al):
    """Reference words with nothing written for them after the last written word (3 or more)."""
    n = 0
    for R, H, ok in reversed(al):
        if H: break
        n += len(R)
    return n if n >= 3 else 0

def load(tag): return {x["id"]: x["raw"] for x in map(json.loads, open(e.RES / tag / "raw.jsonl", encoding="utf-8"))}

def main():
    refs = dict(l.split("\t")[:2] for l in open(e.ROOT / "testset/smoke/reference.tsv", encoding="utf-8").read().splitlines()[1:] if l)
    rows, rest = [], []
    for tag in MODELS:
        hyp = load(tag); t = dict.fromkeys(["total", "ref5", "ref6", "english", "spelling", "lost_end", "remaining"], 0)
        for cid, ref in refs.items():
            r, h = e.norm(ref), e.norm(hyp[cid]); E = lambda a, b: sum(e.edits(a, b))
            e0, e1, r2 = E(r, h), E(r[CUT5.get(cid, 0):], h), r[CUT6.get(cid, 0):]
            e2 = E(r2, h); h2 = swap_english(r2, h); e3 = E(r2, h2); e4, al = variant_align(r2, h2); le = lost_end(al)
            for k, v in zip(t, (e0, e0 - e1, e1 - e2, e2 - e3, e3 - e4, le, e4 - le)): t[k] += v
            rest += [{"model": tag, "clip": cid, "reference": " ".join(R), "output": " ".join(H)} for R, H, ok in al if not ok]
        assert t["total"] == sum(v for k, v in t.items() if k != "total")
        rows.append({"model": tag, **t, **{k + "_pct": round(100 * v / t["total"], 1) for k, v in t.items() if k != "total"}})
    e.write(e.RES / "error_attribution.csv", rows); e.write(e.RES / "error_attribution_remaining.csv", rest)
    for x in rows: print(x)

    # Comparisons that cut across the causes above: same steps, two setups of one model.
    def left(tag):
        hyp = load(tag); out = {}
        for c, ref in refs.items():
            r = e.norm(ref)[CUT6.get(c, 0):]; out[c] = variant_align(r, swap_english(r, e.norm(hyp[c])))[0]
        return out
    base = left(MODELS[0])
    for name, tag in (("int8 vs fp16 Core ML", "mozilla_coreml_fp16_bn"), ("split-and-redo off", "mozilla_coreml_int8ane_bn_nosplit"), ("HF token suppression on", "mozilla_coreml_int8ane_bn_suppress"),
                      ("timestamps on", "mozilla_coreml_int8ane_bn_timestamps"), ("original PyTorch, HF decoding", "mozilla_hf_fp16_bn")):
        o = left(tag); d = {c: base[c] - o[c] for c in refs if base[c] != o[c]}
        print(f"default vs [{name}]: default {sum(base.values())}, other {sum(o.values())}, default worse by {sum(v for v in d.values() if v > 0)}, better by {-sum(v for v in d.values() if v < 0)}", d)

if __name__ == "__main__":
    main()
