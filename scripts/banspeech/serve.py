#!/usr/bin/env python3
"""The review dashboard. Local only, standard library only.

    python3 scripts/banspeech/serve.py          # then open http://127.0.0.1:8765

Serves the dev and joined sets. The holdout set is not reachable from here. Reviews are saved to
bench/banspeech/annotations/<set>.json; every save is also added to <set>.history.jsonl, so an
earlier version can always be recovered. The original references are never written to.
"""
import argparse, csv, json, os, re, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; WEB = ROOT / "bench/dashboard"; DATA = ROOT / "bench/banspeech"; NOTES = DATA / "annotations"
SETS = ("dev", "joined")
PAGES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
FIELDS = {"status": ("", "correct", "incorrect", "unsure"), "preferred": ("", "hishab", "tugstugi", "tugstugi_pause", "mozilla", "none", "tie"), "corrected": None, "spellings": None, "english": None, "notes": None}
LOCK = threading.Lock(); AUDIO = {}
for s in SETS:
    p = ROOT / f"testset/banspeech/manifest_{s}.tsv"
    if p.exists(): AUDIO.update({r["id"]: (s, ROOT / r["audio_path"]) for r in csv.DictReader(open(p, encoding="utf-8"), delimiter="\t")})

def notes(s):
    p = NOTES / f"{s}.json"; return json.load(open(p, encoding="utf-8")) if p.exists() else {"set": s, "clips": {}}

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def send(self, body, kind="application/json", code=200, extra=()):
        if not isinstance(body, bytes): body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", kind + ("; charset=utf-8" if "audio" not in kind else "")); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'")
        for k, v in extra: self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)
    def local(self):      # other web pages must not be able to read or write here
        host = self.headers.get("Host", ""); origin = self.headers.get("Origin")
        if re.sub(r":\d+$", "", host) in ("127.0.0.1", "localhost") and origin in (None, f"http://{host}"): return True
        self.send({"error": "local use only"}, code=403); return False
    def do_GET(self):
        if not self.local(): return
        path, _, q = self.path.partition("?"); s = q.removeprefix("set=")
        if path in PAGES: name, kind = PAGES[path]; return self.send((WEB / name).read_bytes(), kind)
        if path == "/api/data" and s in SETS:
            p = DATA / f"results/{s}/dashboard.json"; first = DATA / f"review_first_{s}.tsv"
            if not p.exists(): return self.send({"error": f"No scores for {s} yet. Run scripts/banspeech/evaluate.py"}, code=404)
            d = json.load(open(p, encoding="utf-8")); d["notes"] = notes(s)["clips"]
            d["review_first"] = {r["id"]: r["why"] for r in csv.DictReader(open(first, encoding="utf-8"), delimiter="\t")} if first.exists() else {}
            return self.send(d)
        m = re.fullmatch(r"/audio/([a-z0-9_]+)\.wav", path)
        if m and m[1] in AUDIO and AUDIO[m[1]][1].exists():
            b = AUDIO[m[1]][1].read_bytes(); r = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
            if not r: return self.send(b, "audio/wav", extra=[("Accept-Ranges", "bytes")])
            a, z = int(r[1]), min(int(r[2] or len(b) - 1), len(b) - 1)
            if a > z: return self.send(b"", "audio/wav", 416, [("Content-Range", f"bytes */{len(b)}")])
            return self.send(b[a:z+1], "audio/wav", 206, [("Accept-Ranges", "bytes"), ("Content-Range", f"bytes {a}-{z}/{len(b)}")])
        self.send({"error": "not found"}, code=404)
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(min(n, 200_000))
        if not self.local(): return
        if n > 200_000 or self.headers.get("Content-Type", "").split(";")[0] != "application/json": return self.send({"error": "JSON only"}, code=400)
        try: d = json.loads(body)
        except ValueError: return self.send({"error": "bad JSON"}, code=400)
        s = d.get("set") if isinstance(d, dict) else None
        if s not in SETS: return self.send({"error": "unknown set"}, code=400)
        if self.path == "/api/note":
            c, v = d.get("id"), d.get("note")
            if c not in AUDIO or AUDIO[c][0] != s or not isinstance(v, dict): return self.send({"error": "unknown clip"}, code=400)
            v = {k: v.get(k, "") for k in FIELDS}
            if any(not isinstance(x, str) or (FIELDS[k] and x not in FIELDS[k]) for k, x in v.items()): return self.send({"error": "bad value"}, code=400)
            v["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
            with LOCK:
                NOTES.mkdir(parents=True, exist_ok=True); a = notes(s)
                if any(v[k] for k in FIELDS): a["clips"][c] = v
                else: a["clips"].pop(c, None)
                with open(NOTES / f"{s}.history.jsonl", "a", encoding="utf-8") as f: f.write(json.dumps({"id": c, **v}, ensure_ascii=False) + "\n")
                tmp = NOTES / f".{s}.json.tmp"; tmp.write_text(json.dumps(a, ensure_ascii=False, indent=1), encoding="utf-8"); os.replace(tmp, NOTES / f"{s}.json")
            return self.send({"ok": True, "updated": v["updated"]})
        if self.path == "/api/recompute":
            with LOCK: r = subprocess.run([sys.executable, str(ROOT / "scripts/banspeech/evaluate.py"), "--set", s], capture_output=True, text=True, cwd=ROOT)
            return self.send({"ok": r.returncode == 0, "log": (r.stdout + r.stderr)[-3000:]}, code=200 if r.returncode == 0 else 500)
        self.send({"error": "not found"}, code=404)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("--port", type=int, default=8765); a = ap.parse_args()
    print(f"Dashboard: http://127.0.0.1:{a.port}   (Ctrl+C stops it)", flush=True)
    try: ThreadingHTTPServer(("127.0.0.1", a.port), Handler).serve_forever()
    except KeyboardInterrupt: pass
