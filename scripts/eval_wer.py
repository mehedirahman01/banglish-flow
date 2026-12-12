#!/usr/bin/env python3
"""Score banglish-cli output against reference sentences.

    python3 scripts/eval_wer.py references.tsv results.tsv
    python3 scripts/eval_wer.py testset/smoke/reference.tsv results.tsv bangla

The optional third argument picks the column to score: "banglish" (default)
or "bangla" (the model's Bangla-script output, for public datasets whose
reference transcripts are in Bangla script). The reference file needs a
column with the same name.

results.tsv is what banglish-cli prints (file, seconds, bangla, banglish).
Prints word error rate (WER), English-word accuracy, latency, and the most
common wrong words, which are the first things to add to the word tables.

Spelling variants are normalized before scoring (e.g. "achhe" == "ache"),
so a different-but-fine spelling isn't counted as an error. Edit VARIANTS.
"""
import sys, re, collections, statistics, unicodedata

VARIANTS = [  # (pattern, replacement), applied to both sides
    (r"chh", "ch"), (r"ee", "i"), (r"oo", "u"), (r"w", "o"),
    (r"(?<=[^aeiou])h(?=[aeiou])", ""),  # bh->b, kh->k ... only for scoring
]

def norm(s, loose):
    s = unicodedata.normalize("NFC", s).lower()  # one encoding per letter (e.g. য়)
    # Drop punctuation and symbols only. (\w would also drop Bangla vowel signs.)
    s = "".join(" " if unicodedata.category(c)[0] in "PS" and c != "'" else c for c in s)
    words = s.split()
    if loose:
        out = []
        for w in words:
            for p, r in VARIANTS:
                w = re.sub(p, r, w)
            out.append(w)
        words = out
    return words

def align(ref, hyp):
    """Levenshtein alignment. Returns (errors, list of (ref_word, hyp_word|None))."""
    n, m = len(ref), len(hyp)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1): d[i][0] = i
    for j in range(m + 1): d[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i][j] = min(d[i-1][j] + 1, d[i][j-1] + 1, d[i-1][j-1] + (ref[i-1] != hyp[j-1]))
    pairs, i, j = [], n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0 and d[i][j] == d[i-1][j-1] + (ref[i-1] != hyp[j-1]):
            pairs.append((ref[i-1], hyp[j-1])); i -= 1; j -= 1
        elif i > 0 and d[i][j] == d[i-1][j] + 1:
            pairs.append((ref[i-1], None)); i -= 1
        else:
            pairs.append((None, hyp[j-1])); j -= 1
    return d[n][m], pairs[::-1]

def load_tsv(path, key_col, val_cols):
    out = {}
    with open(path, encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        for line in f:
            cols = line.rstrip("\n").split("\t")
            if len(cols) < len(header): continue
            row = dict(zip(header, cols))
            out[row[key_col]] = row
    return out

ENGLISH = set("""meeting office deadline email mail phone call message text send reply check project report
presentation file link class exam boss team client plan update late free busy online wifi laptop app apps
code bug test release version settings password login account whatsapp google zoom slack share download upload
cancel done sorry thanks okay please good problem idea order delivery payment bill card shopping coffee lunch
dinner weekend ticket flight hotel uber traffic jam location address photo video movie gym doctor medicine
ready help network episode cricket match slide slides opinion favor details minute twenty drive iphone mac
battery fast package otp setting shirt discount bkash tension""".split())

def main():
    col = sys.argv[3] if len(sys.argv) > 3 else "banglish"
    loose_ok = col == "banglish"
    refs = load_tsv(sys.argv[1], "id", [col])
    hyps = load_tsv(sys.argv[2], "file", [col])
    strict_err = loose_err = total = 0
    en_total = en_ok = 0
    wrong = collections.Counter()
    secs = []
    missing = 0
    for sid, r in refs.items():
        if sid not in hyps:
            missing += 1; continue
        h = hyps[sid]
        ref_s, hyp_s = norm(r[col], False), norm(h[col], False)
        e, pairs = align(ref_s, hyp_s)
        strict_err += e; total += len(ref_s)
        le, _ = align(norm(r[col], loose_ok), norm(h[col], loose_ok))
        loose_err += le
        for a, b in pairs:
            if a is not None and a != b:
                wrong[(a, b or "∅")] += 1
            if a in ENGLISH:
                en_total += 1; en_ok += (a == b)
        try: secs.append(float(h["seconds"]))
        except (KeyError, ValueError): pass
    if total == 0:
        print("No matching sentences. Check the ids in both files."); return
    print(f"Sentences scored: {len(refs) - missing}  (missing audio: {missing})")
    print(f"WER strict:  {100*strict_err/total:.1f}%")
    print(f"WER loose:   {100*loose_err/total:.1f}%   (spelling variants forgiven)")
    if en_total:
        print(f"English words kept in English: {100*en_ok/en_total:.1f}%  ({en_ok}/{en_total})")
    if secs:
        secs.sort()
        p95 = secs[min(len(secs)-1, int(0.95*len(secs)))]
        print(f"Seconds per sentence (whole file, not live latency): median {statistics.median(secs):.2f}, p95 {p95:.2f}")
    print("\nMost common wrong words (expected -> got):")
    for (a, b), c in wrong.most_common(25):
        print(f"  {c:3d}  {a} -> {b}")

if __name__ == "__main__":
    main()
