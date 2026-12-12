# Banglish Flow

Banglish Flow is an on-device voice typing project for people who speak Bengali and type it in Latin letters.

It turns spoken Bengali, often mixed with English, into Banglish text. The goal is a dictation tool for Mac and iPhone that never sends audio to a server. This repository holds the working core: a Swift speech-to-Banglish pipeline with a command-line tool, and the benchmarks used to choose its speech model.

**This project is a work in progress.** There is no finished app yet. See [Status](#status).

## The problem

Many Bangladeshis write messages in Banglish, which is Bengali written in Latin letters with English words mixed in. Current speech models do not support this well:

- Bengali speech models write in Bengali script, not in Latin letters.
- English words inside a Bengali sentence are spelled phonetically in Bengali letters or are lost.
- No public model that converts Bengali speech directly to Banglish was found ([research notes](MODEL_RESEARCH.md)).

## Example

| Step | Text |
| --- | --- |
| Spoken | কালকে office-এ আসতে একটু late হবে, meeting-টা তিনটায় শুরু করো |
| Typical speech model output | কালকে অফিসে আসতে একটু লেট হবে, মিটিংটা তিনটায় শুরু করো |
| Romanizer output today | Kalke ofise aste ektu late hobe, mitingta tintay shuru koro. |
| Goal | Kalke office e ashte ektu late hobe, meeting ta tintay shuru koro. |

The sentence is an illustration, not a benchmark clip. The third row shows the romanizer's actual output for the text in the second row. "Late" is correct because it is in the small English word list. "Office" and "meeting" are also in the list, but not with Bengali endings attached. The planned English recovery step is meant to close this gap.

## Status

| Part | State |
| --- | --- |
| Speech recognition from audio files | Works through WhisperKit. The pipeline still uses Mozilla's Whisper turbo model for Bengali |
| Romanizer and text cleanup | Both work. They use small word lists and letter rules, and have 21 unit tests |
| Speech model choice | **Hishab Titu Conformer is the provisional choice.** It is not yet integrated into the Swift pipeline |
| Human validation of the test references | **Pending** |
| English recovery (converting English words in Bengali letters back to English spelling) | **Planned, not built.** Only a lookup list of about 150 words exists |
| Live microphone capture and text insertion | Not built |
| Mac and iPhone apps | **Not finished.** No interface exists yet |

## Architecture

```mermaid
flowchart LR
    A[Microphone capture] -.-> B[Voice activity detection]
    B -.-> C[Speech recognition<br/>Bengali script]
    C --> E[Romanizer<br/>word lists, then letter rules]
    C -.-> D[English recovery]
    D -.-> E
    E --> F[Cleanup<br/>fillers, spacing, punctuation]
    F -.-> G[Insert into the active app]

    classDef planned stroke-dasharray: 5 5
    class A,B,D,G planned
```

The solid boxes exist today and run on audio files. The dashed boxes are planned.

| Path | Contents |
| --- | --- |
| `Sources/BanglishCore` | Romanizer, cleanup and word lists. Written in pure Swift; no model needed |
| `Sources/BanglishASR` | WhisperKit transcriber and full pipeline |
| `Sources/banglish-cli` | Command-line tool that transcribes audio files and prints Bengali and Banglish text |
| `Sources/asr-bench`, `bench/`, `scripts/` | Benchmark runner, model workers, scoring scripts and review dashboard |
| `Tests/` | Unit tests for the core |

**Technology:** Swift, WhisperKit, Core ML and the Neural Engine; Python with PyTorch and NVIDIA NeMo for the benchmarks; plain HTML and JavaScript for the dashboard.

## Choosing the speech model

1. **Research:** ten candidates were compared using model cards and papers. [MODEL_RESEARCH.md](MODEL_RESEARCH.md)
2. **Screening:** six models were tested on 20 public clips, with checks on whether Core ML conversion caused errors. [MODEL_COMPARISON.md](MODEL_COMPARISON.md)
3. **Real speech:** the two best models and the current model were tested on 150 clips from BanSpeech. [BANSPEECH_COMPARISON.md](BANSPEECH_COMPARISON.md)
4. **Next:** the references will be validated by a person, and the models will then be run once on the 50 holdout clips.

## Results

**BanSpeech development set: 150 clips, 13.2 minutes, 13 recordings.** Word error rate (WER) is given in %; lower is better.

| Model | WER, normalized | WER, strict | Drama | Interviews | Missing words | Median time per clip |
| --- | --- | --- | --- | --- | --- | --- |
| tugstugi Whisper medium | **16.6** | 21.8 | 19.6 | 11.7 | 4.0 | 2.88 s |
| tugstugi, split at pauses | 17.6 | 22.6 | 21.8 | 11.5 | 4.7 | 2.52 s |
| Hishab Titu Conformer | 18.8 | 24.6 | 25.2 | **10.9** | **3.5** | **0.33 s** |
| Mozilla Whisper turbo (in the pipeline now) | 41.7 | 46.5 | 54.0 | 35.5 | 8.1 | 2.14 s |

- **The results do not reliably separate tugstugi and Hishab.** The difference is 2.2 points, with a 95% confidence interval of −1.6 to 4.3 when clips from the same recording are kept together. Both are clearly better than Mozilla's model.
- **Hishab is preferred for now** because its accuracy is similar, it is about nine times faster than tugstugi, and it uses about half the memory. However, its licence does not allow commercial use.
- **Times are for whole audio files, not live dictation latency.** Live latency has not been measured. The test machine was an Apple M2 with 8 GB of memory, and other apps were open.
- **The 50 holdout clips are untouched.** No model has been run on them.
- **These numbers are provisional.** The references have not yet been validated by a person, and 43 of the 150 have an automatic warning.

## How the evaluation works

- **Clips:** 200 clips were chosen from five BanSpeech domains (drama, interviews, lectures, talk shows and news), using a fixed seed, before any model was run. No recording appears in both the development set and the holdout set. [BANSPEECH_DATASET.md](BANSPEECH_DATASET.md)
- **Overlap check:** one recording was found in tugstugi's published training data and excluded.
- **Scoring:** both a strict WER and a normalized WER are reported. The normalized WER ignores spelling variants that sound the same. If a model fails or returns no text, every word in the clip counts as missing.
- **Uncertainty:** confidence intervals come from a paired bootstrap, by clip and by recording.
- **References:** these are never changed automatically. When models disagree with a reference, it is only marked for review.

## Setup

The project was tested with macOS 27.2 and Xcode 27.2 (Swift 6.4) on an Apple M2. The package needs Swift 5.10 or newer and macOS 14 or newer.

```sh
git clone https://github.com/mehedirahman01/banglish-flow.git
cd banglish-flow
swift build -c release
swift test
```

The tests do not need a model. You can also try the romanizer on its own:

```sh
echo 'আমার মিটিং আছে' | .build/release/asr-bench romanize
```

To transcribe audio, you need a Core ML model folder. To make one, you need Python 3.11 and about 15 GB of free disk space. Follow the steps in [scripts/conversion/README.md](scripts/conversion/README.md).

```sh
.build/release/banglish-cli <model-folder> <audio files or folder>
```

## Reproducing the benchmarks

Model weights, audio and transcripts are not included in this repository. The scripts download them from their sources at fixed revisions.

| Variable | Meaning | Default |
| --- | --- | --- |
| `BANGLISH_MODELS_DIR` | Model weights and Python environments | `~/BanglishModels` |
| `BANGLISH_DATA_DIR` | Downloaded datasets | `$BANGLISH_MODELS_DIR/.datasets` |

[bench/README.md](bench/README.md) lists every command in order, from setting up the environments, models and test sets to running, resuming and scoring the benchmarks. The tested package versions are in [requirements/](requirements). The score tables are in `bench/results/` and `bench/banspeech/results/`.

### Review dashboard

The dashboard is a local page for listening to clips, comparing model output and correcting references. It needs the prepared clips and at least one finished benchmark run.

```sh
python3 scripts/banspeech/serve.py      # then open http://127.0.0.1:8765
```

The page can be reached only from your own computer, and it does not show the holdout set.

## Limitations

- The references have not been validated yet.
- The development set has only one drama and one talk show, so each of those scores describes a single show.
- BanSpeech spells English words in Bengali letters and has few full English phrases, so it cannot be used to measure English accuracy.
- Live latency, natural pauses, laptop and phone microphones, background noise and iPhone performance have not been tested.
- The romanizer misspelled roughly one word in six in a small informal sample (nine clips).
- The published training data lists may be incomplete, so undetected overlap with the test clips is possible.

## Roadmap

1. Validate the references, freeze the settings and run the holdout set once.
2. Bring the chosen model into the Swift pipeline.
3. Build English recovery and test it on a separate set of real mixed speech.
4. Measure live latency.
5. Build the Mac app, then the iPhone app.

## Licensing

The original source code in this repository is under the [MIT License](LICENSE).

This licence does not cover the models and datasets, which keep their own terms. Two of them matter most:

- **Hishab Titu Conformer** is licensed under CC-BY-NC-4.0. A product built on it cannot be used commercially without permission.
- **BanSpeech** is treated as non-commercial. Its page and its metadata give different licences, and this project follows the stricter one.

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for details and sources.

## References and acknowledgements

- **BanSpeech:** Samin et al., "BanSpeech: A Multi-Domain Bangla Speech Recognition Benchmark Toward Robust Performance in Challenging Conditions", IEEE Access 12, 2024, [doi 10.1109/ACCESS.2024.3371478](https://doi.org/10.1109/ACCESS.2024.3371478)
- **MediBeng:** [pr0mila-gh0sh/MediBeng](https://huggingface.co/datasets/pr0mila-gh0sh/MediBeng), synthetic Bengali-English speech
- **Bangla Speech Corpus v1:** [ragibhasan/bangla_speech_corpus_v1](https://huggingface.co/datasets/ragibhasan/bangla_speech_corpus_v1)
- **Models:** [Hishab Titu Conformer](https://huggingface.co/hishab/titu_stt_bn_conformer_large), [tugstugi Whisper medium](https://huggingface.co/bengaliAI/tugstugi_bengaliai-asr_whisper-medium), [Mozilla Whisper turbo for Bengali](https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn), [OpenAI Whisper](https://github.com/openai/whisper)
- **Tools:** [WhisperKit](https://github.com/argmaxinc/argmax-oss-swift), [whisperkittools](https://github.com/argmaxinc/whisperkittools), [NVIDIA NeMo](https://github.com/NVIDIA/NeMo)
