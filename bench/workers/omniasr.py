#!/usr/bin/env python3
"""Runs a Meta Omnilingual ASR CTC model through the official omnilingual-asr package.
Same JSON lines as asr-bench. args: options.json wav...
options: model_card, device (cpu), dtype (float32). CTC models ignore the language."""
import json, os, sys, time, wave
t0 = time.time()
OUT = os.fdopen(os.dup(1), "w"); os.dup2(2, 1)
def emit(**d): print(json.dumps(d, ensure_ascii=False), file=OUT, flush=True)
import numpy as np, torch
from omnilingual_asr.models.inference.pipeline import ASRInferencePipeline
o = json.load(open(sys.argv[1])); wavs = sys.argv[2:]
import_s = time.time() - t0; t0 = time.time()
pipe = ASRInferencePipeline(model_card=o["model_card"], device=o.get("device", "cpu"), dtype=getattr(torch, o.get("dtype", "float32")))
emit(event="loaded", load_s=time.time() - t0, import_s=import_s, params=sum(p.numel() for p in pipe.model.parameters()))
def dur(p):
    with wave.open(p) as w: return w.getnframes() / w.getframerate()
for k, p in enumerate([wavs[0]] + wavs):
    cid = os.path.splitext(os.path.basename(p))[0]
    try:
        t = time.time()
        with torch.inference_mode(): text = pipe.transcribe([p], batch_size=1)[0].strip()
        wall = time.time() - t
        if k == 0: emit(event="warmup", wall_s=wall); continue
        emit(event="clip", id=cid, raw=text, wall_s=wall, audio_s=dur(p), language=None, token_limit_hit=False, decode_calls=1)
    except Exception as e:
        print("failed", cid, repr(e), file=sys.stderr)
        if k: emit(event="clip", id=cid, raw="", error=repr(e)[:500])
