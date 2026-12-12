#!/usr/bin/env python3
"""Runs the models on a BanSpeech set, one model at a time. Safe to stop and start again.

    python3 scripts/banspeech/run.py                     # every model, dev and joined sets
    python3 scripts/banspeech/run.py hishab --set dev
    python3 scripts/banspeech/run.py --status

Each transcript is written to bench/banspeech/results/<set>/<model>/raw.jsonl as soon as it is
done. The same command picks up where it stopped; finished clips are not run again. A clip that
failed is kept as a failure; --retry-failed tries it once more. sessions.jsonl has one line per
start: load time, warm-up, memory, swap, versions. Three clips from the older test set are
transcribed first as a warm-up and never scored. Model loading is not part of any clip time.
The holdout set is locked behind --holdout-i-have-frozen-the-config.
"""
import argparse, csv, json, os, platform, re, subprocess, sys, tempfile, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from benchmark_models import swap_mb, used_mb
from local_paths import load_config, need

CFG = load_config(ROOT / "bench/banspeech/config.json"); OUT = ROOT / "bench/banspeech/results"
home = lambda c: os.path.expanduser(c) if c.startswith("~") else c
sh = lambda *c: subprocess.run(c, capture_output=True, text=True).stdout.strip()

def versions(m):
    v = {"macos": platform.mac_ver()[0], "chip": sh("sysctl", "-n", "machdep.cpu.brand_string"), "memory_gb": int(sh("sysctl", "-n", "hw.memsize")) / 2**30,
         "power": sh("pmset", "-g", "batt").split("'")[1] if "'" in sh("pmset", "-g", "batt") else "", "load_average": os.getloadavg()[0]}
    exe = home(CFG["runtimes"][m["runtime"]]["command"][0])
    if "python" in exe:
        code = "import importlib.metadata as m,sys;print(sys.version.split()[0]);[print(p,m.version(p)) for p in ('torch','transformers','nemo_toolkit','numpy') if any(d.metadata['Name'].replace('-','_')==p for d in m.distributions())]"
        out = sh(exe, "-c", code).splitlines(); v["python"] = out[0] if out else ""; v.update(x.split() for x in out[1:])
    else:
        r = json.load(open(ROOT / "Package.resolved")); pins = r.get("pins") or r["object"]["pins"]
        v.update({p.get("identity", p.get("package")): p["state"].get("version") for p in pins if "whisperkit" in str(p).lower() or "argmax" in str(p).lower()})
        v["swift"] = sh("swift", "--version").splitlines()[0]
    return v

def pressure():
    m = re.search(r"free percentage: (\d+)%", sh("memory_pressure")); return int(m[1]) if m else None

def read(p): return [json.loads(l) for l in open(p, encoding="utf-8")] if p.exists() else []

def run(m, part, retry):
    rows = list(csv.DictReader(open(need(ROOT / CFG["sets"][part]), encoding="utf-8"), delimiter="\t")); d = OUT / part / m["tag"]; d.mkdir(parents=True, exist_ok=True)
    done = {e["id"] for e in read(d / "raw.jsonl") if not (retry and e.get("error"))}; todo = [r for r in rows if r["id"] not in done]
    print(f"== {part} / {m['tag']}: {len(done)} done, {len(todo)} to do", flush=True)
    if not todo: return
    opts = {"language": m["language"], **m["options"]}
    opts = {k: CFG["paths"].get(v[1:], v) if isinstance(v, str) and v.startswith("@") else v for k, v in opts.items()}
    json.dump(opts, open(d / "options.json", "w"), indent=1)
    cmd = [home(c.replace("{model}", m.get("model", "")).replace("{options}", str(d / "options.json"))) for c in CFG["runtimes"][m["runtime"]]["command"]]
    ids = {r["id"] for r in todo}; stop = threading.Event()
    st = {"used0": used_mb(), "peak": 0.0, "swap0": swap_mb(), "swap_peak": 0.0, "low": 100}
    def sample():
        while not stop.wait(1): st["peak"] = max(st["peak"], used_mb()); st["swap_peak"] = max(st["swap_peak"], swap_mb()); st["low"] = min(st["low"], pressure() or 100)
    th = threading.Thread(target=sample, daemon=True); th.start(); t0, n, info = time.time(), 0, {}; skip = len(CFG["warmup_clips"])
    with tempfile.NamedTemporaryFile("w+", delete=False) as err, open(d / "raw.jsonl", "a", encoding="utf-8") as out:
        p = subprocess.Popen(["/usr/bin/time", "-l"] + cmd + [str(ROOT / w) for w in CFG["warmup_clips"]] + [str(ROOT / r["audio_path"]) for r in todo], stdout=subprocess.PIPE, stderr=err, text=True, cwd=ROOT)
        for line in p.stdout:
            try: e = json.loads(line)
            except ValueError: continue
            k = e.pop("event", "")
            if k == "loaded": info["load_s"] = e["load_s"]
            elif k == "warmup": info["first_inference_s"] = e["wall_s"]
            elif k == "memory": info["mps_driver_mb"] = e["mps_driver_bytes"] / 2**20
            elif k == "clip" and (skip := skip - 1) < 0 and e["id"] in ids:
                if e.get("wall_s") and e.get("audio_s"): e["rtf"] = e["wall_s"] / e["audio_s"]
                out.write(json.dumps(e, ensure_ascii=False) + "\n"); out.flush(); n += 1; ids.discard(e["id"])
                if n % 25 == 0: print(f"   {n}/{len(todo)}  swap {swap_mb():.0f} MB", flush=True)
        p.wait()
    stop.set(); th.join(); log = open(err.name).read(); os.unlink(err.name); open(d / "stderr.txt", "a").write(log)
    num = lambda k: (lambda f: int(f[-1]) / 2**20 if f else None)(re.findall(r"(\d+)\s+" + k, log))
    s = {"date": time.strftime("%Y-%m-%d %H:%M:%S"), "exit_code": p.returncode, "clips_asked": len(todo), "clips_returned": n, **info, "process_s": time.time() - t0,
         "peak_footprint_mb": num("peak memory footprint"), "peak_rss_mb": num("maximum resident set size"), "system_memory_growth_mb": st["peak"] - st["used0"],
         "swap_before_mb": st["swap0"], "swap_peak_mb": st["swap_peak"], "swap_after_mb": swap_mb(), "lowest_free_memory_pct": st["low"], "versions": versions(m)}
    with open(d / "sessions.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps(s, ensure_ascii=False) + "\n")
    print(f"   exit {p.returncode}, {n}/{len(todo)} clips in {s['process_s']:.0f} s, load {info.get('load_s', 0):.1f} s, swap {s['swap_before_mb']:.0f} -> {s['swap_after_mb']:.0f} MB, lowest free memory {st['low']}%", flush=True)
    if n < len(todo): print(f"   {len(todo) - n} clips missing. Run the same command again to continue.", flush=True)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("models", nargs="*"); ap.add_argument("--set", choices=list(CFG["sets"])); ap.add_argument("--status", action="store_true"); ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--holdout-i-have-frozen-the-config", action="store_true", dest="frozen"); a = ap.parse_args()
    if a.set == "holdout" and not a.frozen: sys.exit("The holdout set is locked. See --help.")
    models = {m["tag"]: m for m in CFG["models"]}
    for x in a.models: x in models or sys.exit(f"Unknown model {x}. Known: {', '.join(models)}")
    for part in [a.set] if a.set else ["dev", "joined"]:
        for tag in a.models or models:
            if a.status: print(part, tag, len({e["id"] for e in read(OUT / part / tag / "raw.jsonl")}), "done")
            else: run(models[tag], part, a.retry_failed)
if __name__ == "__main__": main()
