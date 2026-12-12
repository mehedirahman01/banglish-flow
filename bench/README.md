# ASR benchmarks

Two benchmarks, kept apart:

- **20 public clips** (`testset/smoke`): 10 synthetic Bangla-English, 10 real broadcast. Enough to drop weak models, not to pick one. Report: [MODEL_COMPARISON.md](../MODEL_COMPARISON.md)
- **BanSpeech** (`testset/banspeech`): 150 development clips of real speech, and 50 locked holdout clips. Report: [BANSPEECH_COMPARISON.md](../BANSPEECH_COMPARISON.md)

You need an Apple silicon Mac, Xcode, [uv](https://docs.astral.sh/uv/) and about 10 GB of free disk for the models in the BanSpeech test, plus 15 GB while converting to Core ML. Run everything from the repository root. The scripts use macOS tools to measure memory.

## 1. Build and set paths

```sh
swift build -c release
export BANGLISH_MODELS_DIR="$HOME/BanglishModels"      # optional, this is the default
M="$BANGLISH_MODELS_DIR"; mkdir -p "$M"
```

Datasets go to `$BANGLISH_DATA_DIR`, by default `$BANGLISH_MODELS_DIR/.datasets`. The steps below use the default.

## 2. Python environments

Each runtime has its own environment, because their versions conflict. The benchmark scripts themselves need only Python 3.11 or newer and its standard library.

```sh
uv venv --python 3.11 "$M/.dataenv" && uv pip install --python "$M/.dataenv/bin/python" -r requirements/data.txt
uv venv --python 3.11 "$M/.nemoenv" && uv pip install --python "$M/.nemoenv/bin/python" -r requirements/nemo.txt
```

The Whisper workers use the environment at `$M/.whisperkittools/.venv`. `scripts/convert_model.sh` creates it, see [conversion steps](../scripts/conversion/README.md). To run only the PyTorch Whisper models, create it directly. Do that only if you will not run the conversion, because the script then skips its own installation:

```sh
uv venv --python 3.11 "$M/.whisperkittools/.venv" && uv pip install --python "$M/.whisperkittools/.venv/bin/python" -r requirements/whisper.txt
```

## 3. Models

```sh
# hishab (non-commercial licence)
"$M/.nemoenv/bin/hf" download hishab/titu_stt_bn_conformer_large titu_stt_bn_conformer_large.nemo \
  --revision 42041012a7cdb9df071eac4cef33b8a6182eb687 --local-dir "$M/hishab_titu_stt_bn_conformer_large"
# tugstugi, stored as float16 while downloading
"$M/.whisperkittools/.venv/bin/python" scripts/conversion/fetch_fp16.py bengaliAI/tugstugi_bengaliai-asr_whisper-medium \
  da605cc1bd2f60a18d8e440e977ddfa921a88e63 "$M/bengaliAI_tugstugi-whisper-medium-fp16"
```

Mozilla's Core ML model is made with the [conversion steps](../scripts/conversion/README.md).

## 4. Test sets

Build the 20 clips first: BanSpeech runs use three of them as a warm-up.

```sh
D="$M/.datasets"; PY="$M/.dataenv/bin/python"
$PY scripts/conversion/smokeset_download.py "$D"
$PY scripts/conversion/smokeset_make.py "$D" testset/smoke

$PY scripts/banspeech/prepare.py            # about 290 MB, five of the thirteen domains
$PY scripts/banspeech/make_joined.py        # side test with pauses
python3 scripts/banspeech/make_subsets.py   # repeat-timing and mixed-clip subsets
```

## 5. BanSpeech

```sh
python3 scripts/banspeech/run.py --set dev         # all four setups; or name some: run.py hishab --set dev
python3 scripts/banspeech/run.py --set joined
python3 scripts/banspeech/run.py --status
python3 scripts/banspeech/evaluate.py
python3 scripts/banspeech/pick_review.py           # suggests clips to review first
python3 scripts/banspeech/serve.py                 # dashboard at http://127.0.0.1:8765, stop with Ctrl-C
```

- **Resume:** run the same command again. Finished clips are skipped. `--retry-failed` tries failed clips once more.
- **After reviewing:** run `evaluate.py` again, or press "Recompute scores" in the dashboard.
- **Holdout:** `run.py` and `evaluate.py` refuse the 50 holdout clips unless you add `--holdout-i-have-frozen-the-config`. Use it once, after the settings are frozen.

## 6. The 20-clip test

```sh
python3 scripts/benchmark_models.py --list
python3 scripts/benchmark_models.py titu_conformer_nemo_cpu tugstugi_medium_hf_fp16_bn mozilla_coreml_int8ane_bn
python3 scripts/evaluate_models.py
```

With `--all` it runs 16 setups, which need more models:

```sh
PW="$M/.whisperkittools/.venv/bin/python"; export HF_HOME="$M/.hf-cache"
$PW scripts/conversion/dl_shhossain.py
$PW -c "from huggingface_hub import snapshot_download as d; d('mozilla-ai/whisper-large-v3-turbo-bn', revision='ae19d9c2647ce68383e519b69d535a4d2eae579d')"
$PW scripts/conversion/fetch_fp16.py openai/whisper-large-v3-turbo 41f01f3fe87f28c78e2fbf8b568835947dd65ed9 "$M/openai_whisper-large-v3-turbo-hf"
# omniASR. The default install fails on macOS, so it needs these pins and a libsndfile
uv venv --python 3.11 "$M/.omnienv" && uv pip install --python "$M/.omnienv/bin/python" omnilingual-asr      # fairseq2 0.6, torch 2.8.0
uv pip install --python "$M/.omnienv/bin/python" torchaudio==2.8.0 soundfile 'pyarrow<21' 'pandas<3'
mkdir -p "$M/.omnienv/extra_libs"
ln -s "$M/.omnienv/lib/python3.11/site-packages/_soundfile_data/libsndfile_arm64.dylib" "$M/.omnienv/extra_libs/libsndfile.1.dylib"
```

Then `attribute_errors.py` and `write_comparison.py` rebuild the error split and the tables of `MODEL_COMPARISON.md`. They need all 16 results. `write_comparison.py` stops if the report was edited by hand.

shhossain: the full weights are already fine-tuned and were used alone. The small LoRA adapter in that repository does not match the change from OpenAI's weights, so it was not applied.

## Files

| Path | What | In Git |
| --- | --- | --- |
| `config.json`, `banspeech/config.json` | Models, settings, test sets | Yes |
| `workers/` | One runner per Python runtime | Yes |
| `dashboard/` | The review page | Yes |
| `data/` | English word lists; count of unspoken words at the start of five references | Yes |
| `results/comparison.csv`, `error_attribution.csv` | Scores per model setup, 20 clips | Yes |
| `banspeech/results/<set>/domains.csv`, `differences.csv` | Scores per domain, and model against model | Yes |
| `banspeech/english_coverage.csv` | English words per BanSpeech domain | Yes |
| `banspeech/review_first_dev.tsv` | The 25 clips to review first, IDs only | Yes |
| `results/<tag>/`, `banspeech/results/<set>/<model>/`, `per_clip.csv` and the rest | Raw model text, per-clip scores, dashboard data | No, they quote transcripts |
| `banspeech/annotations/` | Human reviews with history. Original references are never changed | No |

## Known limits

- **References:** 5 of the 10 broadcast references start with words that are not in the clip (45 of 208 words).
  Models from four separate families start at the same later word, and the neighbouring audio confirms `dw_..00067`.
  Two kinds of columns deal with this: `*_ref_fixed` leaves out only those words, `excl5_*` leaves out the 5 clips.
  `somoy_tv_06_seg00210` looks wrong in the same way (5 words). It was found later and is NOT corrected in any column.
- **omniASR English labels:** it wrote most mixed clips in Devanagari or Gujarati. The sound matcher reads only Bengali
  and Latin letters, so its "wrong" and "missing" counts mostly mean "wrong alphabet".
- **Training overlap:** whether any model was trained on these public clips is unknown.
- **English labels:** "phonetic" is decided by a sound matcher. Unrelated Bengali words match by chance 0.4% of the time
  (30 of 6,808 pairs). It is slightly strict: ইয়র for "your" is scored wrong.
- **Old and new WER:** `eval_wer.py` gives 55.0% and the new script 54.3% for the same text, because the new one
  reads the curly apostrophe in "It’s" as part of the word.
- **Memory:** Core ML's Neural Engine memory is not counted in the process, so WhisperKit footprints are far too low.
- **Speed:** whole-file time, not live dictation delay. Other apps were open and the machine was swapping, which hits the PyTorch runs hardest.
- **Load times:** "first" is not a true cold start unless the Mac was just restarted. Core ML also compiles for the Neural Engine on first use.
