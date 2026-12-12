#!/usr/bin/env python3
"""Runs a Hugging Face Whisper checkpoint (original PyTorch weights) on wav files.

Started by scripts/benchmark_models.py; prints the same JSON lines as asr-bench.
args: options.json wav...
options: model_dir, tokenizer_dir, device (mps|cpu), dtype (float16|float32),
         language ("bn"|"auto"), timestamps, max_tokens (total, incl. prompt),
         suppress ("config"|"none"), num_beams,
         pause_split (off unless set): {"min_pause_s", "quiet_db", "min_chunk_s"}.
           Cuts the audio in the middle of every pause and decodes each piece alone.
Weights are copied to the device one tensor at a time, so a 3.2 GB float32 file
never sits in memory as a whole.
"""
import json, os, sys, time, wave
os.environ.setdefault("HF_HUB_OFFLINE", "1"); os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
t0 = time.time()
import numpy as np, torch
from safetensors import safe_open
from transformers import (GenerationConfig, WhisperConfig, WhisperFeatureExtractor,
                          WhisperForConditionalGeneration, WhisperTokenizerFast)

def emit(**d): print(json.dumps(d, ensure_ascii=False), flush=True)

o = json.load(open(sys.argv[1])); wavs = sys.argv[2:]
ex = os.path.expanduser
mdir, dev, dtype = ex(o["model_dir"]), o.get("device", "mps"), getattr(torch, o.get("dtype", "float16"))
torch.set_grad_enabled(False)
import_s = time.time() - t0; t0 = time.time()

cfg = WhisperConfig.from_pretrained(mdir); cfg.use_cache = True
with torch.device("meta"): model = WhisperForConditionalGeneration(cfg)
sd = {}
with safe_open(mdir + "/model.safetensors", "pt") as f:
    for k in f.keys(): sd[k] = f.get_tensor(k).to(dtype).to(dev)
missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
assert set(missing) <= {"proj_out.weight"} and not unexpected, (missing, unexpected)
model.tie_weights(); del sd
assert not any(p.is_meta for p in model.parameters()), "weights missing"
# Fixed sinusoidal encoder positions come from the checkpoint; nothing is re-initialised.
model.eval()
model.generation_config = GenerationConfig.from_pretrained(mdir)
g = model.generation_config
if not getattr(g, "lang_to_id", None):
    # Older exports lack these; take them from the checkpoint's own forced_decoder_ids.
    ids = dict(json.load(open(mdir + "/config.json"))["forced_decoder_ids"])
    g.is_multilingual, g.lang_to_id, g.task_to_id, g.no_timestamps_token_id = True, {"<|bn|>": ids[1]}, {"transcribe": ids[2]}, ids[3]
g.forced_decoder_ids = None
if o.get("suppress", "config") == "none": g.suppress_tokens = None; g.begin_suppress_tokens = None
tok = WhisperTokenizerFast.from_pretrained(ex(o.get("tokenizer_dir", mdir)))
fe = WhisperFeatureExtractor(feature_size=cfg.num_mel_bins)
emit(event="loaded", load_s=time.time() - t0, import_s=import_s)

def read(path):
    with wave.open(path) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2), path
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768

limit = int(o.get("max_tokens", 448))
def run(x):
    feats = fe(x, sampling_rate=16000, return_tensors="pt").input_features.to(dev, dtype)
    kw = dict(task="transcribe", return_timestamps=bool(o.get("timestamps", False)), do_sample=False,
              num_beams=int(o.get("num_beams", 1)), max_new_tokens=limit - 4 - 1)
    if o.get("language", "bn") != "auto": kw["language"] = o["language"] if "language" in o else "bn"
    ids = model.generate(feats, **kw)[0].tolist()
    if dev == "mps": torch.mps.synchronize()
    text_ids = [i for i in ids if i < 50257]
    lang = next((tok.convert_ids_to_tokens(i)[2:-2] for i in ids if 50259 <= i <= 50358), None)
    return tok.decode(text_ids, skip_special_tokens=True).strip(), ids, lang, len(text_ids) >= limit - 5

def pause_cuts(x, min_pause_s, quiet_db, min_chunk_s):
    """Sample positions to cut at. A pause is min_pause_s or more in which the level stays
    quiet_db below the clip's own loud parts (95th percentile). Pieces shorter than min_chunk_s stay joined."""
    if len(x) < 800: return []
    db = np.array([20 * np.log10(np.sqrt(np.mean(x[i:i+400] ** 2)) + 1e-9) for i in range(0, len(x) - 399, 160)])
    quiet = np.append(db < np.percentile(db, 95) - quiet_db, False); cuts, start = [], None
    for i, q in enumerate(quiet):
        if q and start is None: start = i
        elif not q and start is not None:
            if start > 0 and i < len(db) and (i - start) / 100 >= min_pause_s: cuts.append((start + i) * 80)
            start = None
    out, last = [], 0
    for c in cuts:
        if c - last >= min_chunk_s * 16000 and len(x) - c >= min_chunk_s * 16000: out.append(c); last = c
    return out

def run_split(x):
    cuts = pause_cuts(x, **o["pause_split"]); parts = [run(y) for y in np.split(x, cuts)]
    return (" ".join(t for t, *_ in parts if t), [i for _, i, *_ in parts], parts[0][2], any(h for *_, h in parts),
            [round(c / 16000, 2) for c in cuts])

for n, p in enumerate([wavs[0]] + wavs):
    cid = os.path.splitext(os.path.basename(p))[0]
    try:
        x = read(p); t = time.time(); extra = {}
        if o.get("pause_split"): text, tokens, lang, hit, cuts = run_split(x); extra = {"cuts_s": cuts}
        else: text, ids, lang, hit = run(x); tokens = [ids]
        wall = time.time() - t
        if n == 0: emit(event="warmup", wall_s=wall); continue
        emit(event="clip", id=cid, raw=text, wall_s=wall, audio_s=len(x) / 16000, language=lang or o.get("language"),
             token_limit_hit=hit, decode_calls=len(tokens), tokens=tokens, **extra)
    except Exception as e:
        if n: emit(event="clip", id=cid, raw="", error=repr(e)[:500])
        else: print("warmup failed", repr(e), file=sys.stderr)
if dev == "mps": emit(event="memory", mps_driver_bytes=torch.mps.driver_allocated_memory())
