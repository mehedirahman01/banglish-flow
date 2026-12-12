# Model comparison

Screening test of Bengali speech models on 20 public clips, 12 December 2026, on an Apple M2 with 8 GB of memory.
Built by `scripts/write_comparison.py` from `bench/results/`.

How far to trust each number:

- **Measured:** computed from saved model output or a timer on the test machine. Every table is measured unless its heading says otherwise.
- **Estimate:** depends on a rule or a judgement, such as deciding that a Bengali spelling "sounds like" an English word.
- **Published:** taken from a model's own page and not checked here.

## Main results

- tugstugi and hishab make clearly fewer errors than the current default on broadcast speech: 22.7% and 23.3% against 37.4%, with unspoken reference words removed.
- In the three models analysed, roughly two thirds of the strict word errors are probably not mishearings (estimate). They are faulty references, spelling variants, or English heard correctly and written in Bengali letters.
- int8 cost no net accuracy. Core ML conversion and WhisperKit decoding together cost about 5 words over the 20 clips, too few to tell from chance.
- No model writes both good Bengali and English in Latin letters.

## Method

- Every model got the same 16 kHz files, ran alone in its own process, and used greedy decoding. Whisper models were told the language is Bengali unless marked automatic. Raw text was saved before romanizing.
- **WER and CER** are strict. Text is NFC-normalized, lower-cased, and stripped of punctuation. A correct word in the wrong alphabet counts as an error. Empty or failed clips would count as fully deleted; there were none.
- **"English forgiven"** (estimate) also accepts English words written in Bengali letters, judged by a sound matcher. It matched 30 of 6,808 unrelated word pairs by chance (0.4%).
- **"Reference fixed"** leaves out the 45 reference words that are not in the audio of five clips. **"Without 5 clips"** drops those clips.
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

| Clip | Type | Seconds | Reference words |
| --- | --- | --- | --- |
| `medibeng_01` | mixed, synthetic | 4.9 | 12 |
| `medibeng_02` | mixed, synthetic | 6.0 | 11 |
| `medibeng_03` | mixed, synthetic | 4.4 | 11 |
| `medibeng_04` | mixed, synthetic | 5.7 | 11 |
| `medibeng_05` | mixed, synthetic | 5.3 | 11 |
| `medibeng_06` | mixed, synthetic | 6.1 | 12 |
| `medibeng_07` | mixed, synthetic | 5.5 | 16 |
| `medibeng_08` | mixed, synthetic | 6.4 | 11 |
| `medibeng_09` | mixed, synthetic | 4.0 | 9 |
| `medibeng_10` | mixed, synthetic | 5.6 | 10 |
| `dw_bangla_10_seg00067` | broadcast, real | 10.9 | 33 |
| `dw_bangla_10_seg00072` | broadcast, real | 6.1 | 11 |
| `dw_bangla_10_seg00150` | broadcast, real | 10.3 | 30 |
| `dw_bangla_10_seg00225` | broadcast, real | 9.2 | 15 |
| `dw_bangla_10_seg00291` | broadcast, real | 10.6 | 31 |
| `somoy_tv_06_seg00139` | broadcast, real | 6.5 | 20 |
| `somoy_tv_06_seg00156` | broadcast, real | 5.0 | 19 |
| `somoy_tv_06_seg00210` | broadcast, real | 5.5 | 19 |
| `somoy_tv_06_seg00330` | broadcast, real | 4.1 | 8 |
| `somoy_tv_06_seg00539` | broadcast, real | 5.5 | 22 |

Mixed clips come from `pr0mila-gh0sh/MediBeng`, broadcast clips from `ragibhasan/bangla_speech_corpus_v1` (DW Bangla and Somoy TV).
Transcripts and model output are not published here, because the broadcast corpus may not be redistributed. `bench/README.md` shows how to rebuild the set.

## Accuracy

All values in %, lower is better. Strict scores, references as published:

| Model | WER, all | 95% interval | CER, all | WER, mixed | CER, mixed | WER, broadcast | CER, broadcast |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tugstugi medium | 44.7 | 37-53 | 36.8 | 54.4 | 48.3 | 39.4 | 30.8 |
| hishab Conformer | 45.7 | 38-53 | 34.7 | 56.1 | 47.1 | 39.9 | 28.2 |
| Mozilla turbo-bn, original | 53.4 | 43-64 | 37.2 | 60.5 | 46.8 | 49.5 | 32.2 |
| Mozilla turbo-bn, current default | 54.3 | 45-64 | 37.2 | 60.5 | 46.8 | 51.0 | 32.3 |
| shhossain turbo-bn | 67.1 | 60-74 | 42.1 | 64.9 | 43.4 | 68.3 | 41.5 |
| omniASR CTC 300M | 78.9 | 65-94 | 59.0 | 95.6 | 83.7 | 69.7 | 46.1 |
| OpenAI turbo, forced Bengali | 79.2 | 67-88 | 58.8 | 53.5 | 41.8 | 93.3 | 67.6 |
| OpenAI turbo, automatic language | 224.8 | 80-561 | 213.0 | 59.6 | 52.4 | 315.4 | 296.3 |

With the reference problem handled:

| Model | WER, all, reference fixed | CER, all, reference fixed | WER, broadcast, reference fixed | CER, broadcast, reference fixed | WER without 5 clips | 95% interval | CER without 5 clips | WER, broadcast without 5 clips |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tugstugi medium | 35.7 | 27.2 | 22.7 | 13.5 | 43.3 | 34-54 | 35.4 | 26.0 |
| hishab Conformer | 36.8 | 24.8 | 23.3 | 10.3 | 43.9 | 34-55 | 34.6 | 24.7 |
| Mozilla turbo-bn, original | 45.8 | 27.9 | 35.6 | 15.6 | 50.8 | 41-61 | 35.3 | 35.6 |
| Mozilla turbo-bn, current default | 46.9 | 27.8 | 37.4 | 15.5 | 51.9 | 43-62 | 35.4 | 38.4 |
| shhossain turbo-bn | 61.7 | 33.4 | 59.5 | 26.8 | 65.8 | 57-74 | 40.8 | 67.1 |
| omniASR CTC 300M | 75.5 | 52.7 | 61.3 | 32.6 | 93.6 | 82-102 | 76.1 | 90.4 |
| OpenAI turbo, forced Bengali | 76.5 | 53.1 | 92.6 | 60.5 | 69.5 | 55-82 | 56.2 | 94.5 |
| OpenAI turbo, automatic language | 248.7 | 231.6 | 381.0 | 347.8 | 315.0 | 66-828 | 310.5 | 713.7 |

If the sixth, probable clip is corrected too, broadcast WER is 20.9% for tugstugi, 20.9% for hishab and 36.1% for the current default.

Difference from the current default, in WER points with 95% interval. Negative is better. If the interval includes zero, the 20 clips can't tell the two apart.

| Model | All, reference fixed | Broadcast, reference fixed | Mixed, English forgiven (estimate) |
| --- | --- | --- | --- |
| tugstugi medium | -11.2 (-16.5 to -6.5) | -14.7 (-24.1 to -7.4) | +6.1 (-10.6 to +25.7) |
| hishab Conformer | -10.1 (-16.7 to -4.2) | -14.1 (-25.8 to -4.4) | -0.9 (-12.0 to +11.1) |
| Mozilla turbo-bn, original | -1.1 (-4.0 to +1.9) | -1.8 (-6.7 to +3.2) | -1.8 (-7.3 to +2.7) |
| shhossain turbo-bn | +14.8 (+5.7 to +23.1) | +22.1 (+12.9 to +32.4) | +14.9 (+3.2 to +25.5) |

## English words

62 English words in the 10 mixed references. "In Latin letters" is measured; the other labels are estimates from the sound matcher.

| Model | Correct, in Latin letters | Correct, in Bengali letters | Wrong | Missing | WER, mixed, English forgiven |
| --- | --- | --- | --- | --- | --- |
| tugstugi medium | 0 | 44 | 0 | 18 | 15.8 |
| hishab Conformer | 0 | 55 | 6 | 1 | 8.8 |
| Mozilla turbo-bn, original | 0 | 60 | 2 | 0 | 7.9 |
| Mozilla turbo-bn, current default | 0 | 58 | 3 | 1 | 9.6 |
| shhossain turbo-bn | 12 | 46 | 3 | 1 | 24.6 |
| omniASR CTC 300M | 0 | 2 | 38 | 22 | 93.9 |
| OpenAI turbo, forced Bengali | 60 | 0 | 2 | 0 | 53.5 |
| OpenAI turbo, automatic language | 53 | 0 | 6 | 3 | 59.6 |

omniASR wrote most mixed clips in Devanagari or Gujarati, which the matcher can't read, so its "wrong" and "missing" mostly mean "wrong alphabet".

## Failures

Number of clips out of 20:

| Model | Empty | Failed | Cut short | Repetition | Far too long |
| --- | --- | --- | --- | --- | --- |
| tugstugi medium | 0 | 0 | 4 | 0 | 0 |
| hishab Conformer | 0 | 0 | 0 | 0 | 0 |
| Mozilla turbo-bn, original | 0 | 0 | 0 | 0 | 0 |
| Mozilla turbo-bn, current default | 0 | 0 | 1 | 0 | 0 |
| shhossain turbo-bn | 0 | 0 | 0 | 0 | 0 |
| omniASR CTC 300M | 0 | 0 | 3 | 0 | 0 |
| OpenAI turbo, forced Bengali | 0 | 0 | 1 | 0 | 0 |
| OpenAI turbo, automatic language | 0 | 0 | 2 | 2 | 2 |

"Cut short" means at least 3 reference words are missing at the end, or the token limit was hit and not recovered.
tugstugi lost the whole English sentence in `medibeng_02`, `_08` and `_10`. Cutting those clips at their 0.4 s pause brought all three sentences back.
That was tried only on the clips that had failed, so it shows a possible fix, not a tested one.

## Speed and memory

| Model | Runs on | Median s | P95 s | Median RTF | First load s | Second load s | Peak RSS / footprint |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tugstugi medium | PyTorch, GPU | 2.84 | 5.07 | 0.49 | 2.26 | 2.1 | 0.5 / 3.3 GB |
| hishab Conformer | NeMo, CPU | 0.27 | 0.36 | 0.05 | 1.66 | 1.24 | 1.9 / 2.0 GB |
| Mozilla turbo-bn, original | PyTorch, GPU | 4.29 | 23.27 | 0.77 | 13.02 | 21.41 | 1.1 / 4.2 GB |
| Mozilla turbo-bn, current default | WhisperKit, Neural Engine | 2.48 | 8.56 | 0.46 | 27.49 | 0.5 | not measurable |
| shhossain turbo-bn | PyTorch, GPU | 3.11 | 5.55 | 0.53 | 11.29 | 7.78 | 1.0 / 3.9 GB |
| omniASR CTC 300M | fairseq2, CPU | 0.41 | 0.77 | 0.07 | 1.46 | 1.61 | 2.4 / 2.7 GB |
| OpenAI turbo, forced Bengali | PyTorch, GPU | 2.06 | 6.33 | 0.4 | 2.54 | 2.23 | 0.5 / 4.6 GB |
| OpenAI turbo, automatic language | PyTorch, GPU | 2.88 | 8.82 | 0.5 | 2.29 | 2.34 | 0.5 / 4.6 GB |

- **These are whole-file times, not live dictation delay.** Live delay was not measured.
- **The machine was short of memory** and swapping during all runs, with other apps open. The PyTorch models suffer most. The original Mozilla model's P95 of 23.27 s is probably mostly that: shhossain has the same architecture and took 5.55 s.
- **Runtimes differ,** so speeds compare these setups, not the architectures.
- **P95** is the second-slowest of 20 clips.
- **First load** is not a true cold start. The disk cache was not cleared, and for Core ML it can include compiling for the Neural Engine.
- **Memory:** footprint includes GPU memory and is the better figure. Core ML keeps Neural Engine memory outside the process, so it could not be measured.

## Does our conversion or decoding cause errors?

| Model | WER | 95% interval | WER, mixed | WER, broadcast | Cut short | Repetition | Median s | P95 s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Current default | 54.3 | 45-64 | 60.5 | 51.0 | 1 | 0 | 2.48 | 8.56 |
| 16-bit encoder | 54.7 | 45-64 | 60.5 | 51.4 | 0 | 0 | 3.7 | 11.22 |
| Hugging Face token suppression | 54.3 | 45-64 | 60.5 | 51.0 | 1 | 0 | 2.39 | 8.38 |
| No language/task prompt | 56.8 | 47-68 | 65.8 | 51.9 | 1 | 1 | 2.65 | 8.93 |
| Split-and-redo off | 58.1 | 49-66 | 60.5 | 56.7 | 5 | 0 | 2.57 | 3.65 |
| Timestamps on | 67.4 | 54-79 | 60.5 | 71.2 | 0 | 3 | 2.53 | 14.92 |
| Automatic language | 71.7 | 50-93 | 36.8 | 90.9 | 0 | 0 | 2.39 | 7.65 |
| Original PyTorch | 53.4 | 43-64 | 60.5 | 49.5 | 0 | 0 | 4.29 | 23.27 |
| Original PyTorch, WhisperKit's limits | 59.0 | 50-67 | 60.5 | 58.2 | 4 | 0 | 3.24 | 4.72 |
| Original PyTorch, automatic language | 419.3 | 94-753 | 52.6 | 620.2 | 4 | 3 | 4.16 | 15.7 |

All rows are Mozilla's model. WhisperKit stops after 224 tokens, which 4 of the 20 clips reach. Split-and-redo recovers most of the lost text but makes those clips slower.

## Faulty references

Broadcast clips whose reference starts with words that are not in the audio.

| Clip | Extra words at the start | Status |
| --- | --- | --- |
| `dw_bangla_10_seg00067` | 6 | confirmed |
| `dw_bangla_10_seg00150` | 10 | confirmed |
| `dw_bangla_10_seg00291` | 7 | confirmed |
| `somoy_tv_06_seg00156` | 10 | confirmed |
| `somoy_tv_06_seg00539` | 12 | confirmed |
| `somoy_tv_06_seg00210` | 5 | probable |

- **First five, confirmed:** models from four separate families start at the same later word. The exception is OpenAI on `dw_bangla_10_seg00291`, where it invented an English sentence.
- **`dw_bangla_10_seg00067`** is also confirmed by audio: the missing words are in the clip before it, and the two recordings don't overlap.
- **`somoy_tv_06_seg00210`** is probable. It is not corrected in any table except where stated.
- **Likely cause:** in this dataset, 77 of 136 neighbouring `dw_bangla_10` transcripts repeat each other's words.
- No person has listened to these clips yet.

## Where the word errors come from

Counts are measured by fixed rules, but the split is an **estimate**, because some errors have two causes. Causes are removed one at a time, top to bottom, so the columns add up.

| Cause | Current default | tugstugi | hishab |
| --- | --- | --- | --- |
| Total word errors | 175 | 144 | 147 |
| Faulty reference, 5 confirmed clips | 45 (26%) | 45 (31%) | 45 (31%) |
| Faulty reference, `somoy_tv_06_seg00210` (probable) | 4 (2%) | 4 (3%) | 5 (3%) |
| Correct English in Bengali letters | 58 (33%) | 44 (31%) | 54 (37%) |
| Spelling variants and word splits | 6 (3%) | 3 (2%) | 4 (3%) |
| Speech lost at the end of a clip | 5 (3%) | 20 (14%) | 0 (0%) |
| Remaining, treated as recognition errors | 57 (33%) | 28 (19%) | 39 (26%) |

- **Spelling rule:** ি=ী, ু=ূ, ন=ণ, শ=ষ, জ=য, ত=ৎ, ঙ=ং, ঁ ignored, final ো ignored (করব=করবো), and up to three words may join or split (রাস্তা ঘাট = রাস্তাঘাট). Not folded: য় with য, স with শ, other vowels, and conjuncts such as প্রেসক্রিপ্শন.
- **Token limit:** 0 errors left for all three. Without split-and-redo it would cost the default 13 more words overall. tugstugi never reached its limit, and hishab has none.
- **Lost at the end:** 17 of tugstugi's 20 are the three dropped English sentences. The default's 5 are the end of `somoy_tv_06_seg00539`, which the 16-bit version writes, though mostly wrongly.
- **Still in "remaining":** 10 leftover errors are identical in tugstugi and hishab. Some are probably more reference slips, so true recognition errors are somewhat fewer.

Effect of our own choices on the default, after the causes above are removed. These overlap with the table, so don't add them to it:

| Choice | Words it costs | Words it saves | Net errors |
| --- | --- | --- | --- |
| int8 encoder instead of 16-bit | 0 | 1 | -1 |
| Core ML and WhisperKit decoding instead of original PyTorch | 8 | 3 | +5 |
| Split-and-redo on instead of off | 1 | 14 | -13 |
| No token suppression instead of Hugging Face's list | 0 | 1 | -1 |
| No timestamps instead of timestamps | 2 | 48 | -46 |

## Romanizer errors

**Estimate from a small sample.** An informal first pass that no native reader has checked. Three randomly drawn clips from each of three models. An error is a Bengali word the romanizer spells in a way that doesn't match how it is said, whatever the speech model got wrong.

- Pooled: 20 of 128 words, 16%. The differences between models come from which clips were drawn.
- Scaled to all 20 clips, that is roughly 38 to 41 wrong words per model. With only nine clips, anything from about half to one and a half times that is plausible.
- Common patterns: a dropped inherent vowel (নিয়মিত = niymit), lost conjuncts (নির্বাচন = nirachon), and an extra final "o" on English words (ট্রিটমেন্ট = tritmento).

## Limitations

- **20 clips.** Enough to drop weak models, not to pick a production winner.
- **No real mixed speech.** The 10 mixed clips are computer-generated. The 10 real clips are broadcast Bengali with no English in Latin letters.
- **Little casual talk.** Broadcast interviews are not everyday dictation into a laptop or phone.
- **Two sources, few speakers,** so the confidence intervals probably understate the uncertainty.
- **References were not checked by a person.**
- **Training overlap is unknown.** Any of these models may have seen these public clips.
- **Not tested:** live delay, battery, iPhone, background noise, beam search, or converting tugstugi or hishab to Core ML.

## Recommendation

Written before the BanSpeech test. [BANSPEECH_COMPARISON.md](BANSPEECH_COMPARISON.md) has the newer evidence and the current choice.

This is based on a 20-clip screening benchmark: 10 real Bangladeshi broadcast clips and 10 synthetic code-mixed clips. It's enough to pick finalists, not a production winner. Each claim is labelled:
- **[measured]**: measured on the test machine.
- **[published]**: from model cards or papers.
- **[est]**: our estimate.

1. **Best recognition quality: tugstugi Whisper medium and hishab Conformer, tied.** Broadcast WER with the faulty reference words removed is 22.7% vs 23.3%, against 37.4% for the current Mozilla default [measured]. The confidence intervals overlap, so neither is the clear winner. Both beat Mozilla by about 14 points.
2. **Best English preservation: none of the Bangla models writes English in Latin letters.**
   - Stock OpenAI turbo keeps 60 of 62 English words in Latin, but its Bangla is unusable (93% broadcast WER) [measured].
   - Among the Bangla models, Mozilla (58 of 62) and hishab (55 of 62) hear English best, though they write it in Bengali letters [est].
   - tugstugi lost 18 of 62 English words [est], because it dropped whole English sentences in 3 clips. Splitting at pauses recovered them in a quick test, but that needs confirming [measured on 3 clips].
3. **Best accuracy-to-speed tradeoff: hishab, by a wide margin.** 0.27 s median per clip, RTF 0.05, 122M parameters, on CPU in PyTorch [measured]. tugstugi takes 2.8 s per clip and Mozilla 2.5 s (whole-file times with swapping, not live latency).
4. **Best for a Mac with 8 GB: hishab.** Its memory footprint is 2.0 GB on CPU [measured]. An ONNX int8 export would likely make it smaller [est]. tugstugi needs 3.3 GB in PyTorch [measured], and a Core ML Neural Engine conversion like Mozilla's would probably cut that [est].
5. **Best for a future iPhone: hishab's architecture.** It's a small, non-autoregressive CTC model with no 224-token limit [published + est]. **Its license is CC-BY-NC (non-commercial)**, which rules out a commercial app. If commercial use might matter, tugstugi (Apache-2.0) fits the WhisperKit and Core ML path already used for Mozilla's model.
6. **Keep the architecture, but swap the speech model and add one stage:** speech model (Bengali script), then **English back-transliteration**, then the romanizer, then cleanup. English written in Bengali letters is the largest correctable error source: 31 to 37% of each model's word errors [est]. That stage is a free lookup and transliteration step and needs no training.
7. **Fine-tuning isn't needed yet.** Once faulty references, English-in-Bengali-script and spelling variants are removed, true recognition errors are only 19 to 33% of the counted errors [est from the attribution table]. Fine-tuning would also need a cloud GPU. Revisit it only if a larger, real-speech benchmark still shows high error after that.
8. **Next experiment:** a larger test on real conversational speech, comparing tugstugi with pause splitting, hishab and Mozilla. This became the [BanSpeech comparison](BANSPEECH_COMPARISON.md).
