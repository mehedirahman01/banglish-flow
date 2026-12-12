# Core ML conversion

These scripts turn Mozilla's Bengali Whisper model into the Core ML folder that `banglish-cli` loads. They write to `$BANGLISH_MODELS_DIR` (default `~/BanglishModels`) and were made for that one model.

You need macOS, Xcode with its licence accepted, Python 3.11 and about 15 GB of free disk.

| File | What it does |
| --- | --- |
| `../convert_model.sh` | Installs whisperkittools and converts a whole model with the stock tool |
| `convert_encoder.py` | Converts the encoder in float16 with little memory, and compares it with the original. `check` compares the compiled model with PyTorch |
| `convert_encoder_ane.py` | Same, with an attention variant for the Neural Engine. Writes to the `-ane` folder |
| `compress_encoder_int8.py` | Stores encoder weights as int8 (1.2 GB to 609 MB). This let the encoder run on the Neural Engine |
| `fetch_fp16.py` | Downloads a Hugging Face model and stores it as float16 while streaming |
| `dl_shhossain.py` | Downloads `shhossain/whisper-large-v3-turbo-bn` at a fixed revision |
| `smokeset_download.py`, `smokeset_make.py`, `smokeset_peek.py` | Build the 20-clip test set. See `bench/README.md` |

## Steps used

Run from the repository root. The stock tool did not finish the encoder on a machine with 8 GB of memory, so the encoder is converted separately with less memory.

```sh
REPO="$PWD"; M="${BANGLISH_MODELS_DIR:-$HOME/BanglishModels}"; export HF_HOME="$M/.hf-cache"
# 1. Stock tool. The decoder and the mel spectrogram come from here
./scripts/convert_model.sh mozilla-ai/whisper-large-v3-turbo-bn

# 2. Encoder, float16
cd "$M"; mkdir -p .tmp; PY=.whisperkittools/.venv/bin/python; O=mozilla-ai_whisper-large-v3-turbo-bn
$PY "$REPO/scripts/conversion/convert_encoder.py" convert
(cd $O && xcrun coremlcompiler compile AudioEncoder.mlpackage .)
$PY "$REPO/scripts/conversion/convert_encoder.py" check CPU_AND_NE       # 54.4 dB, PASS

# 3. Neural Engine version, int8 encoder. This is the folder used in the benchmarks
N=$O-ane; mkdir -p $N
cp -cR $O/{MelSpectrogram.mlmodelc,TextDecoder.mlmodelc,config.json,generation_config.json,tokenizer.json,tokenizer_config.json} $N/
SDPA=Cat $PY "$REPO/scripts/conversion/convert_encoder_ane.py" convert
mkdir -p .tmp/encoder_fp16_cat && mv $N/AudioEncoder.mlpackage .tmp/encoder_fp16_cat/
$PY "$REPO/scripts/conversion/compress_encoder_int8.py" .tmp/encoder_fp16_cat/AudioEncoder.mlpackage $N/AudioEncoder.mlpackage
(cd $N && xcrun coremlcompiler compile AudioEncoder.mlpackage .)
```

## Notes

- **Not rerun from scratch.** These steps were put together from the scripts and logs of the original conversion. If the stock tool stops before every file exists, compile the saved `.mlpackage` files with `xcrun coremlcompiler`, as in step 2.
- **Version:** the conversion used whisperkittools commit `84f77a83c8f530022ae55fbb1a64b3351ef63c7a`. `convert_model.sh` clones the latest version.
- **A false alarm to expect:** the stock tool reported an argmax accuracy of 0% for the decoder. On the 20 test clips the Core ML and PyTorch models write nearly the same text ([MODEL_COMPARISON.md](../../MODEL_COMPARISON.md)).
- Both model folders use the same float16 decoder. Only the encoder differs.
