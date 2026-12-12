#!/usr/bin/env python3
"""Runs ASR models over the same clips and saves the raw text, before any romanizing.

    python3 scripts/benchmark_models.py --list
    python3 scripts/benchmark_models.py mozilla_coreml_int8ane_bn mozilla_hf_fp16_bn
    python3 scripts/benchmark_models.py --all

Models run one at a time, each in its own process. Writes to bench/results/<tag>/:
  raw.jsonl     one line per clip, in reference order
  summary.json  load times, memory, settings
  stderr.txt    the runner's log
A tag that already has results is skipped. --rerun moves the old folder to
bench/results/_old/ first; nothing is deleted. Needs only the standard library.

Load times: "first" is the load in the main run, "second" is a fresh process
right after it. The disk cache is not purged (that needs sudo), so "first" is
only truly cold after a reboot.
Memory: /usr/bin/time's peak footprint covers the process, including MPS buffers.
Core ML keeps Neural Engine memory OUTSIDE the process, so for WhisperKit
the footprint is far too low; see system_used_peak_delta_mb for a rough view.
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path
from local_paths import load_config, need

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "bench/results"

def used_mb():
    """Memory in use system-wide: active + wired + compressed. Other apps move it too."""
    s = subprocess.run(["vm_stat"], capture_output=True, text=True).stdout
    page = int(re.search(r"page size of (\d+)", s).group(1))
    get = lambda k: int(re.search(re.escape(k) + r":\s+(\d+)", s).group(1))
    return (get("Pages active") + get("Pages wired down") + get("Pages occupied by compressor")) * page / 2**20

def swap_mb():
    s = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True).stdout
    return float(re.search(r"used = ([\d.,]+)M", s).group(1).replace(",", "."))

def launch(cmd, errpath):
    """Runs cmd under /usr/bin/time -l. Returns events, memory figures, exit code."""
    base, peak, stop = used_mb(), [0.0], threading.Event()
    def sample():
        while not stop.wait(0.5): peak[0] = max(peak[0], used_mb())
    th = threading.Thread(target=sample, daemon=True); th.start()
    swap0, t = swap_mb(), time.time(); events = []
    with open(errpath, "a") as err:
        p = subprocess.Popen(["/usr/bin/time", "-l"] + cmd, stdout=subprocess.PIPE, stderr=err, text=True, cwd=ROOT)
        for line in p.stdout:
            try: e = json.loads(line)
            except ValueError: err.write("stdout: " + line); continue
            events.append(e)
            if e.get("event") == "clip": print(f"    {e['id']:24s} {e.get('wall_s', 0):6.2f}s  {e['raw'][:60]}", flush=True)
        p.wait()
    stop.set(); th.join()
    log = open(errpath).read()
    num = lambda k: int(re.findall(r"(\d+)\s+" + k, log)[-1]) / 2**20 if re.search(r"\d+\s+" + k, log) else None
    return events, {"process_seconds": time.time() - t, "peak_rss_mb": num("maximum resident set size"),
                    "peak_footprint_mb": num("peak memory footprint"), "system_used_peak_delta_mb": peak[0] - base,
                    "swap_before_mb": swap0, "swap_after_mb": swap_mb()}, p.returncode

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tags", nargs="*"); ap.add_argument("--config", default=str(ROOT / "bench/config.json"))
    ap.add_argument("--all", action="store_true"); ap.add_argument("--list", action="store_true"); ap.add_argument("--rerun", action="store_true")
    a = ap.parse_args(); cfg = load_config(a.config); models = {m["tag"]: m for m in cfg["models"]}
    if a.list or not (a.tags or a.all):
        for t in models: print(("done  " if (RES / t / "raw.jsonl").exists() else "      ") + t)
        return
    ids = [l.split("\t")[0] for l in open(need(ROOT / cfg["clips"]["reference"]), encoding="utf-8").read().splitlines()[1:] if l]
    wavs = [str(ROOT / cfg["clips"]["audio_dir"] / f"{i}.wav") for i in ids]
    for w in wavs: need(w)
    for tag in (list(models) if a.all else a.tags):
        m, out = models[tag], RES / tag
        if out.exists():
            if not a.rerun: print(f"{tag}: already has results, skipping (use --rerun)"); continue
            (RES / "_old").mkdir(exist_ok=True); shutil.move(out, RES / "_old" / f"{tag}_{time.strftime('%Y%m%d_%H%M%S')}")
        print(f"== {tag}", flush=True)
        free = shutil.disk_usage(ROOT).free / 2**30
        if free < 4: sys.exit(f"Only {free:.1f} GB of disk free. Stopping.")
        opts = {"language": m["language"], **m.get("options", {})}
        for k, v in opts.items():
            if isinstance(v, str) and v.startswith("@") and v[1:] in cfg["paths"]: opts[k] = cfg["paths"][v[1:]]
            if v == "@generation_config":
                opts[k] = json.load(open(Path(m["model"]).expanduser() / "generation_config.json"))["suppress_tokens"]
        tmp = Path(tempfile.mkdtemp(prefix=f"{tag}.partial.", dir=RES)) if RES.exists() else None
        if tmp is None: RES.mkdir(parents=True); tmp = Path(tempfile.mkdtemp(prefix=f"{tag}.partial.", dir=RES))
        json.dump(opts, open(tmp / "options.json", "w"), indent=1)
        home = lambda c: os.path.expanduser(c) if c.startswith("~") else c.replace("=~/", "=" + str(Path.home()) + "/")
        cmd = [home(c.replace("{model}", m.get("model", "")).replace("{options}", str(tmp / "options.json")))
               for c in cfg["runtimes"][m["runtime"]]["command"]]
        ev, mem, code = launch(cmd + wavs, tmp / "stderr.txt")
        clips = {e["id"]: e for e in ev if e.get("event") == "clip"}
        ev2, _, _ = launch(cmd + wavs[:1], tmp / "stderr_second_load.txt") if clips else ([], None, None)
        first = lambda evs, k, f: next((e[f] for e in evs if e.get("event") == k), None)
        with open(tmp / "raw.jsonl", "w", encoding="utf-8") as f:
            for i in ids:   # every clip gets a line, also when the runner died before it
                e = clips.get(i) or {"id": i, "raw": "", "error": "no output from runner"}
                e.pop("event", None); e["empty"] = not e["raw"].strip()
                if e.get("wall_s") and e.get("audio_s"): e["rtf"] = e["wall_s"] / e["audio_s"]
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        json.dump({"tag": tag, "model_config": m, "options": opts, "exit_code": code, "clips_expected": len(ids), "clips_returned": len(clips),
                   "load_first_s": first(ev, "loaded", "load_s"), "load_second_s": first(ev2, "loaded", "load_s"),
                   "first_inference_s": first(ev, "warmup", "wall_s"), "mps_driver_mb": (first(ev, "memory", "mps_driver_bytes") or 0) / 2**20 or None,
                   **mem, "date": time.strftime("%Y-%m-%d %H:%M:%S")}, open(tmp / "summary.json", "w"), indent=1, ensure_ascii=False)
        tmp.rename(out)
        print(f"   exit {code}, {len(clips)}/{len(ids)} clips, load {first(ev, 'loaded', 'load_s')}, peak footprint {mem['peak_footprint_mb']}, swap {mem['swap_before_mb']:.0f}->{mem['swap_after_mb']:.0f} MB", flush=True)

if __name__ == "__main__":
    main()
