#!/usr/bin/env python3
"""Builds MODEL_COMPARISON.md from the files in bench/results. Run after evaluate_models.py and attribute_errors.py.
The report holds scores only, no transcript text, so it can be published. The source datasets may not be.
Refuses to overwrite a MODEL_COMPARISON.md that was edited by hand (pass --force to replace it)."""
import csv, hashlib, json, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import evaluate_models as e
import attribute_errors as a
R = e.RES; OUT = e.ROOT / "MODEL_COMPARISON.md"; STAMP = R / ".model_comparison_sha"
rd = lambda p: list(csv.DictReader(open(R / p, encoding="utf-8")))
C = {r["tag"]: r for r in rd("comparison.csv")}; K = lambda t: {r["id"]: r for r in rd(f"{t}/clips.csv")}; D = "mozilla_coreml_int8ane_bn"
MAIN = [("tugstugi medium", "tugstugi_medium_hf_fp16_bn"), ("hishab Conformer", "titu_conformer_nemo_cpu"), ("Mozilla turbo-bn, original", "mozilla_hf_fp16_bn"), ("Mozilla turbo-bn, current default", D),
        ("shhossain turbo-bn", "shhossain_hf_fp16_bn"), ("omniASR CTC 300M", "omniasr_ctc_300m_cpu"), ("OpenAI turbo, forced Bengali", "openai_turbo_hf_fp16_bn"), ("OpenAI turbo, automatic language", "openai_turbo_hf_fp16_auto")]
VAR = [("Current default", D), ("16-bit encoder", "mozilla_coreml_fp16_bn"), ("Hugging Face token suppression", D + "_suppress"), ("No language/task prompt", D + "_noprefill"), ("Split-and-redo off", D + "_nosplit"),
       ("Timestamps on", D + "_timestamps"), ("Automatic language", "mozilla_coreml_int8ane_auto"), ("Original PyTorch", "mozilla_hf_fp16_bn"), ("Original PyTorch, WhisperKit's limits", "mozilla_hf_fp16_bn_nosuppress_224"), ("Original PyTorch, automatic language", "mozilla_hf_fp16_auto")]
def table(head, rows): return "\n".join(["| " + " | ".join(head) + " |", "|" + " --- |" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows]) + "\n"
def cols(models, names, f): return table(["Model"] + names, [[n] + f(C[t]) for n, t in models])
g = lambda *ks: (lambda r: [r[k] for k in ks])
def six(t):
    E = N = 0
    for i, r in K(t).items():
        if r["group"] == "bengali_only":
            w = e.norm(r["reference"])[a.CUT6.get(i, 0):]; E += sum(e.edits(w, e.norm(r["raw"]))); N += len(w)
    return round(100 * E / N, 1)
def paired(t, ids, k, d, n=5000):
    import random
    rng = random.Random(1); b, c = K(D), K(t); f = lambda s: 100 * sum(int(c[i][k]) - int(b[i][k]) for i in s) / sum(int(b[i][d]) for i in s)
    v = sorted(f([rng.choice(ids) for _ in ids]) for _ in range(n)); return f"{f(ids):+.1f} ({v[int(.025*n)]:+.1f} to {v[int(.975*n)]:+.1f})"
clips = K(D); allc = list(clips); bn = [i for i in allc if clips[i]["group"] == "bengali_only"]; mx = [i for i in allc if i not in bn]
raw = {t: {x["id"]: x for x in map(json.loads, open(R / t / "raw.jsonl"))} for t in C}
att = rd("error_attribution.csv"); left = rd("error_attribution_remaining.csv"); spot = rd("romanizer_spot_check.csv") if (R / "romanizer_spot_check.csv").exists() else []; AN = ["Current default", "tugstugi", "hishab"]
cell = lambda r, k: f"{r[k]} ({float(r[k + '_pct']):.0f}%)"
attr = table(["Cause"] + AN, [["Total word errors"] + [r["total"] for r in att]] + [[n] + [cell(r, k) for r in att] for n, k in (
    ("Faulty reference, 5 confirmed clips", "ref5"), ("Faulty reference, `somoy_tv_06_seg00210` (probable)", "ref6"), ("Correct English in Bengali letters", "english"), ("Spelling variants and word splits", "spelling"),
    ("Speech lost at the end of a clip", "lost_end"), ("Remaining, treated as recognition errors", "remaining"))])
def residual(t):
    h = a.load(t); o = {}
    for i in allc:
        r = e.norm(clips[i]["reference"])[a.CUT6.get(i, 0):]; o[i] = a.variant_align(r, a.swap_english(r, e.norm(h[i])))[0]
    return o
base = residual(D); overlay = []
for n, t in (("int8 encoder instead of 16-bit", "mozilla_coreml_fp16_bn"), ("Core ML and WhisperKit decoding instead of original PyTorch", "mozilla_hf_fp16_bn"), ("Split-and-redo on instead of off", D + "_nosplit"), ("No token suppression instead of Hugging Face's list", D + "_suppress"), ("No timestamps instead of timestamps", D + "_timestamps")):
    o = residual(t); d = [base[i] - o[i] for i in allc]; overlay.append([n, sum(v for v in d if v > 0), -sum(v for v in d if v < 0), f"{sum(d):+d}"])
sw, se = sum(int(r["words"]) for r in spot), sum(int(r["romanizer_errors"]) for r in spot); words = {t: sum(len(x["raw"].split()) for x in raw[t].values()) for t in a.MODELS}
cnt = lambda m: [(r["clip"], r["reference"], r["output"]) for r in left if r["model"] == m]; same = list((Counter(cnt(a.MODELS[1])) & Counter(cnt(a.MODELS[2]))).elements())
ev = [[f"`{i}`", n, "confirmed" if i in a.CUT5 else "probable"] for i, n in a.CUT6.items()]
mem = lambda r: "not measurable" if r["runtime"] == "whisperkit" else f"{float(r['peak_rss_mb'])/1024:.1f} / {float(r['peak_footprint_mb'])/1024:.1f} GB"
lic = {"tugstugi medium": "PyTorch, GPU", "hishab Conformer": "NeMo, CPU", "Mozilla turbo-bn, original": "PyTorch, GPU", "Mozilla turbo-bn, current default": "WhisperKit, Neural Engine", "shhossain turbo-bn": "PyTorch, GPU", "omniASR CTC 300M": "fairseq2, CPU"}
romanizer = "" if not spot else f"""## Romanizer errors

**Estimate from a small sample.** An informal first pass that no native reader has checked. Three randomly drawn clips from each of three models. An error is a Bengali word the romanizer spells in a way that doesn't match how it is said, whatever the speech model got wrong.

- Pooled: {se} of {sw} words, {100*se/sw:.0f}%. The differences between models come from which clips were drawn.
- Scaled to all 20 clips, that is roughly {round(min(words.values())*se/sw)} to {round(max(words.values())*se/sw)} wrong words per model. With only nine clips, anything from about half to one and a half times that is plausible.
- Common patterns: a dropped inherent vowel (নিয়মিত = niymit), lost conjuncts (নির্বাচন = nirachon), and an extra final "o" on English words (ট্রিটমেন্ট = tritmento).

"""
doc = f"""# Model comparison

Screening test of Bengali speech models on 20 public clips, 12 December 2026, on an Apple M2 with 8 GB of memory.
Built by `scripts/write_comparison.py` from `bench/results/`.

How far to trust each number:

- **Measured:** computed from saved model output or a timer on the test machine. Every table is measured unless its heading says otherwise.
- **Estimate:** depends on a rule or a judgement, such as deciding that a Bengali spelling "sounds like" an English word.
- **Published:** taken from a model's own page and not checked here.

## Main results

- tugstugi and hishab make clearly fewer errors than the current default on broadcast speech: {C['tugstugi_medium_hf_fp16_bn']['wer_bengali_only_ref_fixed']}% and {C['titu_conformer_nemo_cpu']['wer_bengali_only_ref_fixed']}% against {C[D]['wer_bengali_only_ref_fixed']}%, with unspoken reference words removed.
- In the three models analysed, roughly two thirds of the strict word errors are probably not mishearings (estimate). They are faulty references, spelling variants, or English heard correctly and written in Bengali letters.
- int8 cost no net accuracy. Core ML conversion and WhisperKit decoding together cost about 5 words over the 20 clips, too few to tell from chance.
- No model writes both good Bengali and English in Latin letters.

## Method

- Every model got the same 16 kHz files, ran alone in its own process, and used greedy decoding. Whisper models were told the language is Bengali unless marked automatic. Raw text was saved before romanizing.
- **WER and CER** are strict. Text is NFC-normalized, lower-cased, and stripped of punctuation. A correct word in the wrong alphabet counts as an error. Empty or failed clips would count as fully deleted; there were none.
- **"English forgiven"** (estimate) also accepts English words written in Bengali letters, judged by a sound matcher. It matched {30} of 6,808 unrelated word pairs by chance (0.4%).
- **"Reference fixed"** leaves out the {sum(a.CUT5.values())} reference words that are not in the audio of five clips. **"Without 5 clips"** drops those clips.
- **Confidence intervals** are 95%, from resampling clips. Scripts and settings: `bench/README.md`, `bench/config.json`.

| Model | Source | Parameters | Licence (published) |
| --- | --- | --- | --- |
| tugstugi medium | `bengaliAI/tugstugi_bengaliai-asr_whisper-medium` | about 764M (from file size) | Apache-2.0 |
| hishab Conformer | `hishab/titu_stt_bn_conformer_large` | 122M | CC-BY-NC-4.0, no commercial use |
| Mozilla turbo-bn | `mozilla-ai/whisper-large-v3-turbo-bn` | about 809M (from file size) | Apache-2.0 |
| shhossain turbo-bn | `shhossain/whisper-large-v3-turbo-bn`, full weights without the LoRA adapter | about 809M (from file size) | Apache-2.0, marked "work in progress" |
| omniASR CTC 300M | `omniASR_CTC_300M` (first version) | 325M (published) | Apache-2.0 |
| OpenAI turbo | `openai/whisper-large-v3-turbo` | about 809M (from file size) | MIT |

### Clips

{table(["Clip", "Type", "Seconds", "Reference words"], [[f"`{i}`", "mixed, synthetic" if i in mx else "broadcast, real", f"{raw[D][i]['audio_s']:.1f}", clips[i]['ref_words']] for i in allc])}
Mixed clips come from `pr0mila-gh0sh/MediBeng`, broadcast clips from `ragibhasan/bangla_speech_corpus_v1` (DW Bangla and Somoy TV).
Transcripts and model output are not published here, because the broadcast corpus may not be redistributed. `bench/README.md` shows how to rebuild the set.

## Accuracy

All values in %, lower is better. Strict scores, references as published:

{cols(MAIN, ["WER, all", "95% interval", "CER, all", "WER, mixed", "CER, mixed", "WER, broadcast", "CER, broadcast"], g("wer", "wer_ci95", "cer", "wer_code_mixed", "cer_code_mixed", "wer_bengali_only", "cer_bengali_only"))}
With the reference problem handled:

{cols(MAIN, ["WER, all, reference fixed", "CER, all, reference fixed", "WER, broadcast, reference fixed", "CER, broadcast, reference fixed", "WER without 5 clips", "95% interval", "CER without 5 clips", "WER, broadcast without 5 clips"], g("wer_ref_fixed", "cer_ref_fixed", "wer_bengali_only_ref_fixed", "cer_bengali_only_ref_fixed", "excl5_wer", "excl5_wer_ci95", "excl5_cer", "excl5_wer_bengali_only"))}
If the sixth, probable clip is corrected too, broadcast WER is {six('tugstugi_medium_hf_fp16_bn')}% for tugstugi, {six('titu_conformer_nemo_cpu')}% for hishab and {six(D)}% for the current default.

Difference from the current default, in WER points with 95% interval. Negative is better. If the interval includes zero, the 20 clips can't tell the two apart.

{table(["Model", "All, reference fixed", "Broadcast, reference fixed", "Mixed, English forgiven (estimate)"], [[n, paired(t, allc, "fixed_errors", "fixed_ref_words"), paired(t, bn, "fixed_errors", "fixed_ref_words"), paired(t, mx, "tolerant_errors", "ref_words")] for n, t in MAIN if t in (*a.MODELS[1:], "mozilla_hf_fp16_bn", "shhossain_hf_fp16_bn")])}
## English words

{C[D]['english_ref_words']} English words in the 10 mixed references. "In Latin letters" is measured; the other labels are estimates from the sound matcher.

{cols(MAIN, ["Correct, in Latin letters", "Correct, in Bengali letters", "Wrong", "Missing", "WER, mixed, English forgiven"], g("english_correct_latin", "english_phonetic_bengali", "english_wrong", "english_missing", "wer_code_mixed_script_tolerant"))}
omniASR wrote most mixed clips in Devanagari or Gujarati, which the matcher can't read, so its "wrong" and "missing" mostly mean "wrong alphabet".

## Failures

Number of clips out of 20:

{cols(MAIN, ["Empty", "Failed", "Cut short", "Repetition", "Far too long"], g("empty", "failed", "truncated", "repetition", "too_long"))}
"Cut short" means at least 3 reference words are missing at the end, or the token limit was hit and not recovered.
tugstugi lost the whole English sentence in `medibeng_02`, `_08` and `_10`. Cutting those clips at their 0.4 s pause brought all three sentences back.
That was tried only on the clips that had failed, so it shows a possible fix, not a tested one.

## Speed and memory

{table(["Model", "Runs on", "Median s", "P95 s", "Median RTF", "First load s", "Second load s", "Peak RSS / footprint"], [[n, lic.get(n, "PyTorch, GPU"), C[t]["median_s"], C[t]["p95_s"], C[t]["median_rtf"], C[t]["load_first_s"], C[t]["load_second_s"], mem(C[t])] for n, t in MAIN])}
- **These are whole-file times, not live dictation delay.** Live delay was not measured.
- **The machine was short of memory** and swapping during all runs, with other apps open. The PyTorch models suffer most. The original Mozilla model's P95 of {C['mozilla_hf_fp16_bn']['p95_s']} s is probably mostly that: shhossain has the same architecture and took {C['shhossain_hf_fp16_bn']['p95_s']} s.
- **Runtimes differ,** so speeds compare these setups, not the architectures.
- **P95** is the second-slowest of 20 clips.
- **First load** is not a true cold start. The disk cache was not cleared, and for Core ML it can include compiling for the Neural Engine.
- **Memory:** footprint includes GPU memory and is the better figure. Core ML keeps Neural Engine memory outside the process, so it could not be measured.

## Does our conversion or decoding cause errors?

{cols(VAR, ["WER", "95% interval", "WER, mixed", "WER, broadcast", "Cut short", "Repetition", "Median s", "P95 s"], g("wer", "wer_ci95", "wer_code_mixed", "wer_bengali_only", "truncated", "repetition", "median_s", "p95_s"))}
All rows are Mozilla's model. WhisperKit stops after 224 tokens, which 4 of the 20 clips reach. Split-and-redo recovers most of the lost text but makes those clips slower.

## Faulty references

Broadcast clips whose reference starts with words that are not in the audio.

{table(["Clip", "Extra words at the start", "Status"], ev)}
- **First five, confirmed:** models from four separate families start at the same later word. The exception is OpenAI on `dw_bangla_10_seg00291`, where it invented an English sentence.
- **`dw_bangla_10_seg00067`** is also confirmed by audio: the missing words are in the clip before it, and the two recordings don't overlap.
- **`somoy_tv_06_seg00210`** is probable. It is not corrected in any table except where stated.
- **Likely cause:** in this dataset, 77 of 136 neighbouring `dw_bangla_10` transcripts repeat each other's words.
- No person has listened to these clips yet.

## Where the word errors come from

Counts are measured by fixed rules, but the split is an **estimate**, because some errors have two causes. Causes are removed one at a time, top to bottom, so the columns add up.

{attr}
- **Spelling rule:** ি=ী, ু=ূ, ন=ণ, শ=ষ, জ=য, ত=ৎ, ঙ=ং, ঁ ignored, final ো ignored (করব=করবো), and up to three words may join or split (রাস্তা ঘাট = রাস্তাঘাট). Not folded: য় with য, স with শ, other vowels, and conjuncts such as প্রেসক্রিপ্শন.
- **Token limit:** 0 errors left for all three. Without split-and-redo it would cost the default {-int(overlay[2][3])} more words overall. tugstugi never reached its limit, and hishab has none.
- **Lost at the end:** 17 of tugstugi's {att[1]['lost_end']} are the three dropped English sentences. The default's {att[0]['lost_end']} are the end of `somoy_tv_06_seg00539`, which the 16-bit version writes, though mostly wrongly.
- **Still in "remaining":** {len(same)} leftover errors are identical in tugstugi and hishab. Some are probably more reference slips, so true recognition errors are somewhat fewer.

Effect of our own choices on the default, after the causes above are removed. These overlap with the table, so don't add them to it:

{table(["Choice", "Words it costs", "Words it saves", "Net errors"], overlay)}
{romanizer}## Limitations

- **20 clips.** Enough to drop weak models, not to pick a production winner.
- **No real mixed speech.** The 10 mixed clips are computer-generated. The 10 real clips are broadcast Bengali with no English in Latin letters.
- **Little casual talk.** Broadcast interviews are not everyday dictation into a laptop or phone.
- **Two sources, few speakers,** so the confidence intervals probably understate the uncertainty.
- **References were not checked by a person.**
- **Training overlap is unknown.** Any of these models may have seen these public clips.
- **Not tested:** live delay, battery, iPhone, background noise, beam search, or converting tugstugi or hishab to Core ML.

## Recommendation

TBD
"""
if OUT.exists() and "--force" not in sys.argv and (not STAMP.exists() or STAMP.read_text() != hashlib.sha256(OUT.read_bytes()).hexdigest()):
    sys.exit("MODEL_COMPARISON.md was edited by hand. Use --force to replace it.")
OUT.write_text(doc, encoding="utf-8"); STAMP.write_text(hashlib.sha256(OUT.read_bytes()).hexdigest()); print("wrote", OUT, len(doc))
print(attr); print(overlay); print(se, sw, words, "6th:", six(a.MODELS[1]), six(a.MODELS[2]), six(D), "shared", len(same))
