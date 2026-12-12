# Bangla ASR model research

Researched 2026-12-12 from model cards, papers and repos. Each claim is labelled as one of:
- **[card]**: published by the model authors.
- **[paper]**: from a third-party paper or benchmark.
- **[est]**: our estimate.
- **[unknown]**: not published.

Published WERs come from different test sets and normalizers, so they are **not comparable across rows**. Our own 20-clip measurements are in [MODEL_COMPARISON.md](MODEL_COMPARISON.md), and the later test on real speech is in [BANSPEECH_COMPARISON.md](BANSPEECH_COMPARISON.md).

## Key context findings

- **No public direct speech-to-Banglish (speech to romanized Bengali) model was found.** Every candidate outputs Bengali script, so the romanizer stays in the pipeline. Searches covered Hugging Face, arXiv and GitHub.
- **No public real code-switched Bangladeshi speech corpus with transcripts was found.** MediBeng and BEHE-CMDisfl are synthetic TTS. English-word handling therefore can't be benchmarked on real speech yet.
- **Apple's SpeechTranscriber (macOS/iOS 26) launched without Bengali** [blog, addpipe.com]. The current locale list should be re-checked in Apple's docs, but it isn't a candidate today.
- On **conversational Bangladeshi speech** (natok dramas, DL Sprint 4.0 / Bengali-Loop), an independent paper compared base models without fine-tuning [paper, arXiv 2603.19256]:

  | Model | WER |
  | --- | --- |
  | Whisper large-v3 | 75.0 |
  | IndicWav2Vec | >40 |
  | BanglaASR (Whisper small) | "garbage output" |
  | Indic Conformer 600M | "no output produced" |
  | OmniASR LLM 7B | "too slow; messy output" |
  | tugstugi Whisper medium | **34.8 (best)** |

  This is the closest public evidence to our use case.

## Candidates

| Model | Architecture / params | Training data | BD vs IN coverage | Published result (dataset) | License | Offline runtimes on Apple Silicon | iPhone potential |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [mozilla-ai/whisper-large-v3-turbo-bn](https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn) (current baseline) | Whisper turbo enc-dec, ~0.8B [card] | Common Voice 21 bn, 21,409 clips [card] | Mixed, mostly read speech [est] | 11.05 WER, 6.06 CER on CV bn test (normalized) [card] | Apache-2.0 | Core ML/WhisperKit (done, ANE int8 encoder), MLX, whisper.cpp, PyTorch MPS | Yes. Encoder ~609 MB int8; decoder is the bottleneck |
| [shhossain/whisper-large-v3-turbo-bn](https://huggingface.co/shhossain/whisper-large-v3-turbo-bn) | Whisper turbo, ~0.8B [card] | [unknown]: card says "Work in progress" | [unknown] | none | Apache-2.0 | Same as above | Same as above |
| [openai/whisper-large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo) | ~0.8B | OpenAI multilingual | Weak Bengali | Large-v3 got 75 WER on natok [paper] | MIT | Same; WhisperKit has prebuilt models | Yes |
| openai/whisper-large-v3 | ~1.55B | OpenAI multilingual | Weak Bengali | 75.0 WER natok [paper]; ~34 CER on FLEURS+CV zero-shot [BuzzASR card] | MIT | Same, but too large for comfort on 8 GB [est] | Poor |
| [bengaliAI/tugstugi_bengaliai-asr_whisper-medium](https://huggingface.co/bengaliAI/tugstugi_bengaliai-asr_whisper-medium) | Whisper medium enc-dec, ~0.77B (card shows 0.8B F32) | Card empty. Name and papers point to Bengali.AI competition data (~1,200 h crowdsourced, 22k speakers, includes BD) [paper, est] | Strong BD [est] | **34.8 WER, best base model on natok conversational** [paper 2603.19256]; backbone of several DL Sprint 4.0 entries [paper 2602.21741] | Apache-2.0 | PyTorch MPS, MLX, whisper.cpp; Core ML via whisperkittools (same family as now) | Yes, similar to turbo. 24 decoder layers vs turbo's 4, so slower decoding [est] |
| [hishab/titu_stt_bn_conformer_large](https://huggingface.co/hishab/titu_stt_bn_conformer_large) | Conformer-CTC large (NeMo), ~120M [est, from NVIDIA base] | 4,426 h: CV, Kaggle comp (1,180 h), MadASR, Shrutilipi, SUBAK.KO, and more [card] | Includes BD (SUBAK.KO, Kaggle) | 7.9 avg WER: CV 6.53, FLEURS 10.46, SUBAK.KO 7.21 [card]; 13.09 WER on BangalASR [benchmark repo] | **CC-BY-NC-4.0 (non-commercial)** | NeMo (PyTorch), exportable to ONNX/Core ML [est] | Very good. Small CTC model, non-autoregressive, fast [est] |
| [facebook omniASR CTC 300M/1B](https://github.com/facebookresearch/omnilingual-asr) | wav2vec2 + CTC: 325M / 975M [card] | 1,600+ languages | [unknown] for Bengali dialects | Per-language CSV only for 7B LLM [card]; 7B was "too slow; messy" on natok [paper] | Apache-2.0 | fairseq2 (PyTorch); MPS support not stated; under 40 s audio | Possible for 300M CTC; conversion effort high [est] |
| [BuzzASR/bengali](https://huggingface.co/BuzzASR/bengali) | Whisper large-v3 fine-tune, 2B listed (F16) | FLEURS + CV 25 | Mostly read speech | 25.6 WER combined FLEURS+CV [card] | MIT | PyTorch only; ~4 GB F16 is too heavy for 8 GB alongside other apps [est] | Poor |
| [ai4bharat indicconformer bn](https://huggingface.co/ai4bharat/indicconformer_stt_bn_hybrid_ctc_rnnt_large) / [600M multi](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual) | Conformer hybrid CTC/RNNT, ~120M / 600M | Indian data (IndicVoices and others) [est] | India-leaning | 21.98 / 23.53 WER on BangalASR [benchmark repo]; 600M produced no output on natok [paper] | MIT (600M is gated) | NeMo fork / ONNX | Good (CTC) |
| [bangla-speech-processing/BanglaASR](https://huggingface.co/bangla-speech-processing/BanglaASR) | Whisper small, 244M | CV bn ~400 h | Read speech | 4.58 WER claimed (CV) [card]; "garbage output" on natok [paper] | MIT | All Whisper runtimes | Very good size-wise |

## Shortlist for local testing

Chosen for, in order: conversational Bangladeshi speech, English handling, accuracy, offline use, speed and memory, and future iPhone use.

1. **mozilla-ai turbo-bn**: the baseline, as the original PyTorch model and as our Core ML fp16 and int8-ANE versions, to measure conversion loss.
2. **bengaliAI/tugstugi whisper-medium**: the strongest independent evidence on Bangladeshi conversational speech.
3. **hishab titu conformer large**: the strongest published numbers, and a small fast CTC model that's ideal for iPhone. Flag: non-commercial license.
4. **openai/whisper-large-v3-turbo (stock)**: Bengali forced vs. auto language detection, to see whether it keeps English words in Latin script.
5. **omniASR CTC 300M** (if fairseq2 installs on macOS): a small Apache-licensed non-Whisper alternative.

Skipped for the first round:
- shhossain turbo-bn: no published data. It's cheap to add later in PyTorch if time allows.
- BuzzASR: 2B params, too heavy for 8 GB.
- IndicConformer: India-leaning, gated, and it failed on natok.
- BanglaASR small: failed on natok.
- Whisper large-v3: too heavy for 8 GB, and stock turbo covers the stock-Whisper question.
