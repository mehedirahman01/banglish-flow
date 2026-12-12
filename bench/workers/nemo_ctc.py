#!/usr/bin/env python3
"""Runs a NeMo CTC checkpoint (.nemo) with greedy decoding. Same JSON lines as asr-bench.
args: options.json wav...   options: model_path, device (cpu|mps)"""
import json, logging, os, sys, time, wave
os.environ.setdefault("HF_HUB_OFFLINE", "1")
t0 = time.time()
import numpy as np, torch
import nemo.collections.asr as nemo_asr
from nemo.utils import logging as nl
nl.setLevel(logging.ERROR)
OUT = os.fdopen(os.dup(1), "w"); os.dup2(2, 1)      # NeMo prints to stdout; keep that out of the JSON
def emit(**d): print(json.dumps(d, ensure_ascii=False), file=OUT, flush=True)
o = json.load(open(sys.argv[1])); wavs = sys.argv[2:]; dev = o.get("device", "cpu")
import_s = time.time() - t0; t0 = time.time()
model = nemo_asr.models.ASRModel.restore_from(os.path.expanduser(o["model_path"]), map_location="cpu").to(dev).eval()
emit(event="loaded", load_s=time.time() - t0, import_s=import_s, params=sum(p.numel() for p in model.parameters()), cls=type(model).__name__)
def read(p):
    with wave.open(p) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2), p
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32768
model.preprocessor.featurizer.dither = 0.0; model.preprocessor.featurizer.pad_to = 0
@torch.inference_mode()
def run(x):
    a = torch.from_numpy(x)[None].to(dev); n = torch.tensor([a.shape[1]], device=dev)
    logp, length, _ = model(input_signal=a, input_signal_length=n)
    best = logp[0, :int(length[0])].argmax(-1).tolist(); blank = logp.shape[-1] - 1
    ids = [t for i, t in enumerate(best) if t != blank and (i == 0 or t != best[i-1])]
    return model.tokenizer.ids_to_text(ids).strip(), ids
for k, p in enumerate([wavs[0]] + wavs):
    cid = os.path.splitext(os.path.basename(p))[0]
    try:
        x = read(p); t = time.time(); text, ids = run(x); wall = time.time() - t
        if k == 0: emit(event="warmup", wall_s=wall); continue
        emit(event="clip", id=cid, raw=text, wall_s=wall, audio_s=len(x) / 16000, language="bn", token_limit_hit=False, decode_calls=1, tokens=[ids])
    except Exception as e:
        print("failed", cid, repr(e), file=sys.stderr)
        if k: emit(event="clip", id=cid, raw="", error=repr(e)[:500])
