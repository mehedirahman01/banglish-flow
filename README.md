# Banglish Flow

On-device voice typing for people who speak Bengali and type it in Latin letters.

Banglish Flow turns spoken Bengali, mixed with English, into Banglish text. It is planned as a dictation tool for Mac and iPhone that works without sending audio to a server. This repository holds the working core: a Swift speech-to-Banglish pipeline with a command-line tool, and the benchmarks used to choose its speech model.

**It is a work in progress.** There is no finished app yet. See [Status](#status).

## The problem

Many Bangladeshis write messages in Banglish: Bengali words in Latin letters, with English words mixed in. Dictation tools don't fit this well:

- Bengali speech models write Bengali script, not Latin letters.
- English words inside a Bengali sentence come out spelled by sound in Bengali letters, or are lost.
- We found no public model that goes directly from Bengali speech to Banglish ([research notes](MODEL_RESEARCH.md)).

## Example

| Step | Text |
| --- | --- |
| Spoken | কালকে office-এ আসতে একটু late হবে, meeting-টা তিনটায় শুরু করো |
| Typical speech model output | কালকে অফিসে আসতে একটু লেট হবে, মিটিংটা তিনটায় শুরু করো |
| Romanizer output today | Kalke ofise aste ektu late hobe, mitingta tintay shuru koro. |
| Goal | Kalke office e ashte ektu late hobe, meeting ta tintay shuru koro. |

The sentence is an illustration, not a benchmark clip. The third row is real output from the romanizer for the text in the second row. "Late" is right because it is in the small English word list. "Office" and "meeting" are in the list too, but not with Bengali endings attached. The planned English recovery step is meant to close that gap.

## Status

| Part | State |
| --- | --- |
| Speech recognition from audio files | Works, through WhisperKit. The pipeline still uses Mozilla's Whisper turbo model for Bengali |
| Romanizer and text cleanup | Work. Small word lists plus letter rules, 21 unit tests |
| Speech model choice | **hishab Titu Conformer is the provisional choice.** It is not integrated into the Swift pipeline yet |
| Human validation of the test references | **Pending** |
| English recovery (English in Bengali letters back to English spelling) | **Planned, not built.** Only a lookup list of about 150 words exists |
| Live microphone capture, text insertion | Not built |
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

Solid boxes exist today and run on audio files. Dashed boxes are planned.

| Path | What |
| --- | --- |
| `Sources/BanglishCore` | Romanizer, cleanup and word lists. Pure Swift, no model needed |
| `Sources/BanglishASR` | WhisperKit transcriber and the full pipeline |
| `Sources/banglish-cli` | Transcribes audio files, prints Bengali and Banglish |
| `Sources/asr-bench`, `bench/`, `scripts/` | Benchmark runner, model workers, scoring, review dashboard |
| `Tests/` | Unit tests for the core |

**Technology:** Swift, WhisperKit, Core ML and the Neural Engine; Python with PyTorch and NVIDIA NeMo for the benchmarks; plain HTML and JavaScript for the dashboard.

## Choosing the speech model

1. **Research:** ten candidates compared from model cards and papers. [MODEL_RESEARCH.md](MODEL_RESEARCH.md)
2. **Screening:** six models on 20 public clips, plus checks that Core ML conversion did not cause the errors. [MODEL_COMPARISON.md](MODEL_COMPARISON.md)
3. **Real speech:** the best two and the current model on 150 clips from BanSpeech. [BANSPEECH_COMPARISON.md](BANSPEECH_COMPARISON.md)
4. **Next:** human validation, then one run on 50 holdout clips.

## Results

**BanSpeech development set: 150 clips, 13.2 minutes, 13 recordings.** Word error rate (WER) in %, lower is better.

| Model | WER, normalized | WER, strict | Drama | Interviews | Missing words | Median time per clip |
| --- | --- | --- | --- | --- | --- | --- |
| tugstugi Whisper medium | **16.6** | 21.8 | 19.6 | 11.7 | 4.0 | 2.88 s |
| tugstugi, split at pauses | 17.6 | 22.6 | 21.8 | 11.5 | 4.7 | 2.52 s |
| hishab Titu Conformer | 18.8 | 24.6 | 25.2 | **10.9** | **3.5** | **0.33 s** |
| Mozilla Whisper turbo (in the pipeline now) | 41.7 | 46.5 | 54.0 | 35.5 | 8.1 | 2.14 s |

- **tugstugi and hishab are not reliably separated.** The difference is 2.2 points, with a 95% range of −1.6 to 4.3 when clips from one recording are kept together. Both are clearly better than Mozilla's model.
- **Why hishab is preferred for now:** similar accuracy, about nine times faster, and about half the memory. Its licence does not allow commercial use.
- **Times are for whole audio files. They are not live dictation latency,** which has not been measured. Test machine: Apple M2, 8 GB of memory, other apps open.
- **The 50 holdout clips are untouched.** No model has been run on them.
- **These numbers are provisional.** References have not been validated by a person, and 43 of the 150 carry an automatic warning.

## How the evaluation works

- **Clips:** 200 from five BanSpeech domains (drama, interviews, lectures, talk shows, news), chosen with a fixed seed before any model was run. No recording is in both the development and the holdout part. [BANSPEECH_DATASET.md](BANSPEECH_DATASET.md)
- **Overlap check:** one recording was found in tugstugi's published training data and excluded.
- **Scoring:** strict WER, and a normalized WER that forgives spelling variants that sound the same. Failed or empty output counts as missing words.
- **Uncertainty:** paired bootstrap, by clip and by recording.
- **References are never changed automatically.** Models disagreeing with a reference only marks it for review.

## Setup

Tested with macOS 27.2, Xcode 27.2 (Swift 6.4) and an Apple M2. The package needs Swift 5.10 or newer and macOS 14 or newer.

```sh
git clone https://github.com/mehedirahman01/banglish-flow.git
cd banglish-flow
swift build -c release
swift test
```

The tests need no model. You can try the romanizer alone:

```sh
echo 'আমার মিটিং আছে' | .build/release/asr-bench romanize
```

To transcribe audio you need a Core ML model folder. Making one takes Python 3.11, about 15 GB of free disk, and the steps in [scripts/conversion/README.md](scripts/conversion/README.md).

```sh
.build/release/banglish-cli <model-folder> <audio files or folder>
```

## Reproducing the benchmarks

Model weights, audio and transcripts are not in this repository. The scripts download them from their sources at fixed revisions.

| Variable | Meaning | Default |
| --- | --- | --- |
| `BANGLISH_MODELS_DIR` | Model weights and Python environments | `~/BanglishModels` |
| `BANGLISH_DATA_DIR` | Downloaded datasets | `$BANGLISH_MODELS_DIR/.datasets` |

[bench/README.md](bench/README.md) has every command in order: environments, models, test sets, running, resuming and scoring. Tested package versions are in [requirements/](requirements). Score tables are in `bench/results/` and `bench/banspeech/results/`.

### Review dashboard

A local page to listen to clips, compare model output and correct references. It needs the prepared clips and at least one finished benchmark run.

```sh
python3 scripts/banspeech/serve.py      # then open http://127.0.0.1:8765
```

It is reachable only from your own computer and does not serve the holdout set.

## Limitations

- The references are not validated yet.
- Drama and talk shows are one show each in the development set, so those scores describe one show.
- BanSpeech spells English in Bengali letters and has few full English phrases. It cannot measure English accuracy.
- Not tested: live delay, natural pauses, laptop and phone microphones, background noise, or anything on an iPhone.
- The romanizer misspelled roughly one word in six in a small informal sample (nine clips).
- Published training data may be incomplete, so undetected overlap with the test clips is possible.

## Roadmap

1. Validate the references, freeze the settings, run the holdout once.
2. Bring the chosen model into the Swift pipeline.
3. Build and test English recovery, with a separate set of real mixed speech.
4. Measure live latency.
5. Mac app, then iPhone.

## Licensing

The original source code in this repository is under the [MIT License](LICENSE).

That licence does not cover the models and datasets, which keep their own terms. Two matter most:

- **hishab Titu Conformer** is CC-BY-NC-4.0. A product built on it cannot be used commercially without permission.
- **BanSpeech** is treated as non-commercial. Its page and its metadata disagree on the licence, and we follow the stricter one.

Details and sources: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## References and acknowledgements

- **BanSpeech:** Samin et al., "BanSpeech: A Multi-Domain Bangla Speech Recognition Benchmark Toward Robust Performance in Challenging Conditions", IEEE Access 12, 2024, [doi 10.1109/ACCESS.2024.3371478](https://doi.org/10.1109/ACCESS.2024.3371478)
- **MediBeng:** [pr0mila-gh0sh/MediBeng](https://huggingface.co/datasets/pr0mila-gh0sh/MediBeng), synthetic Bengali-English speech
- **Bangla Speech Corpus v1:** [ragibhasan/bangla_speech_corpus_v1](https://huggingface.co/datasets/ragibhasan/bangla_speech_corpus_v1)
- **Models:** [hishab Titu Conformer](https://huggingface.co/hishab/titu_stt_bn_conformer_large), [tugstugi Whisper medium](https://huggingface.co/bengaliAI/tugstugi_bengaliai-asr_whisper-medium), [Mozilla Whisper turbo for Bengali](https://huggingface.co/mozilla-ai/whisper-large-v3-turbo-bn), [OpenAI Whisper](https://github.com/openai/whisper)
- **Tools:** [WhisperKit](https://github.com/argmaxinc/argmax-oss-swift), [whisperkittools](https://github.com/argmaxinc/whisperkittools), [NVIDIA NeMo](https://github.com/NVIDIA/NeMo)
