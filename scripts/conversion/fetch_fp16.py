#!/usr/bin/env python3
"""Downloads a Hugging Face safetensors model and writes it as float16 while it streams,
so a float32 file never touches the disk. args: repo revision out_dir
Refuses to start if less than 5 GB would be left, and never overwrites a finished file."""
import json, os, shutil, struct, sys, urllib.request
import numpy as np
repo, rev, out = sys.argv[1], sys.argv[2], os.path.expanduser(sys.argv[3])
os.makedirs(out, exist_ok=True); dst = out + "/model.safetensors"
assert not os.path.exists(dst), "already there: " + dst
base = f"https://huggingface.co/{repo}/resolve/{rev}/"
info = json.load(urllib.request.urlopen(f"https://huggingface.co/api/models/{repo}/revision/{rev}"))
for f in [s["rfilename"] for s in info["siblings"]]:
    if f.endswith((".json", ".txt", ".md")) and not os.path.exists(out + "/" + f):
        open(out + "/" + f, "wb").write(urllib.request.urlopen(base + f).read())
r = urllib.request.urlopen(base + "model.safetensors")
def read(n):
    b = bytearray()
    while len(b) < n:
        c = r.read(min(1 << 20, n - len(b)))
        if not c: raise IOError("stream ended early")
        b += c
    return b
head = json.loads(read(struct.unpack("<Q", read(8))[0])); meta = head.pop("__metadata__", {"format": "pt"})
items = sorted(head.items(), key=lambda kv: kv[1]["data_offsets"][0]); new, pos = {"__metadata__": {**meta, "note": "float16 copy"}}, 0
for k, h in items:
    assert h["dtype"] in ("F32", "F16"), (k, h["dtype"])
    n = 2 * int(np.prod(h["shape"])); new[k] = {"dtype": "F16", "shape": h["shape"], "data_offsets": [pos, pos + n]}; pos += n
free = shutil.disk_usage(out).free; assert free - pos > 5e9, f"would leave {(free - pos) / 1e9:.1f} GB free"
j = json.dumps(new).encode(); j += b" " * (-len(j) % 8); at = 0
with open(dst + ".partial", "wb") as f:
    f.write(struct.pack("<Q", len(j)) + j)
    for k, h in items:
        s, e = h["data_offsets"]; assert s == at, "gap in file"; at = e
        b = read(e - s)
        if h["dtype"] == "F32":
            x = np.frombuffer(b, "<f4"); y = x.astype("<f2"); assert np.isfinite(y).all(), k; b = y.tobytes()
        f.write(b)
assert not r.read(1), "extra data"
os.rename(dst + ".partial", dst); print("saved", dst, round(pos / 1e6), "MB,", len(items), "tensors")
