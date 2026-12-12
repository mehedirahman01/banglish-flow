#!/usr/bin/env python3
"""Scores the BanSpeech runs. Run it again after every review session.

    python3 scripts/banspeech/evaluate.py            # dev and joined sets

Text rules are in textnorm.py. Writes to bench/banspeech/results/<set>/:
  per_clip.csv        every clip and model: errors, rates, flags, time
  domains.csv         every model by domain, by group, and overall
  differences.csv     model A minus model B, with 95% intervals
  english_words.csv   what each model wrote for each English word (estimate)
  reference_audit.tsv clips whose reference deserves a listen, and why
  verified.csv        scores on human-reviewed clips only, old against verified reference
  dashboard.json      the same data for the viewer

- A missing or failed transcript counts as every word deleted.
- Corpus WER = all errors / all reference words. Per-clip medians are separate columns.
- 95% intervals, 5,000 paired resamples: "clips" resamples clips inside each domain,
  "sources" resamples whole recordings. The second is the honest one: clips from one show
  are not independent. Dev has few recordings, so read it as a rough guide.
- cut_off_end / cut_off_start: 3+ reference words missing at that end, AND a model of another
  family heard them, so they are in the audio. Without that check it could be a bad reference.
- invented: 4+ extra words in a row that no other model family wrote.
- The reference audit uses model agreement only to point at clips. It changes no reference.
"""
import argparse, csv, json, random, re, statistics, sys
from collections import Counter, defaultdict
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts/banspeech"), str(ROOT / "scripts")]
from textnorm import align, counts, distance, fold, normalized, strict
from english import english_tokens
from local_paths import need
from evaluate_models import LATIN, align as align_by_sound, repetition, sound_bn, sound_sim

CFG = json.load(open(ROOT / "bench/banspeech/config.json")); RES = ROOT / "bench/banspeech/results"; NOTES = ROOT / "bench/banspeech/annotations"
FAMILY = {"hishab": "hishab", "tugstugi": "tugstugi", "tugstugi_pause": "tugstugi", "mozilla": "mozilla"}
GROUPS = {"conversation (drama + interviews)": ["drama_series", "celebrity_interview"], "spontaneous, not scripted (interviews, lectures, talk shows)": ["celebrity_interview", "class_lecture", "political_talkshow"]}
SOUNDS_ALIKE = 0.70

def rank(v, q): v = sorted(v); return v[max(0, -(-q * len(v) // 100) - 1)] if v else None
r1 = lambda x: None if x is None else round(x, 1)
r2 = lambda x: None if x is None else round(x, 2)

def write(path, rows, tab=False):
    if not rows: path.write_text(""); return
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys(), delimiter="\t" if tab else ","); w.writeheader(); w.writerows(rows)

def score(ref, hyp, same=()):
    """same: {(ref word, hyp word)} a reviewer marked as equally good spellings."""
    out = {}
    for kind, words in (("strict", strict), ("norm", normalized)):
        r, h = words(ref), words(hyp)
        if same:
            ok = {(tuple(words(a)), tuple(words(b))) for a, b in same}; h2, i = [], 0
            while i < len(h):      # write the accepted form the way the reference has it
                for a, b in ok:
                    if b and tuple(h[i:i+len(b)]) == b and any(tuple(r[k:k+len(a)]) == a for k in range(len(r))): h2 += a; i += len(b); break
                else: h2.append(h[i]); i += 1
            h = h2
        p = align(r, h, free_joins=kind == "norm"); c = counts(p); sep = " " if kind == "strict" else ""
        out[kind] = dict(**c, errors=sum(c.values()), words=len(r), chars=len(sep.join(r)), char_errors=distance(sep.join(r), sep.join(h)), pairs=p, r=r, h=h)
    return out

def ends(s):
    """Reference words missing at the start and at the end."""
    ops = [p[0] for p in s["pairs"]]; a = next((i for i, o in enumerate(ops) if o != "D"), len(ops)); b = next((i for i, o in enumerate(reversed(ops)) if o != "D"), len(ops))
    return (a, b) if s["h"] else (0, 0)

def longest_extra(s):
    best, run = [], []
    for op, _, H in s["pairs"]: run = run + [s["h"][H[0]]] if op == "I" else []; best = max(best, run, key=len)
    return best

MALFORMED = re.compile("^[\u0981-\u0983\u09bc\u09be-\u09cd\u09d7]|[\u09be-\u09cc\u09d7][\u09be-\u09cd\u09d7]|\u09cd\u09cd|\u09cd[\u09be-\u09cc]")
def malformed(words):
    """Words that cannot be Bengali spelling: a vowel sign with no letter, two signs in a row, a doubled hasanta."""
    return sum(bool(MALFORMED.search(w)) for w in words)

def heard_inside(word, text):
    """The word's sound appears inside a longer output word (ইকুয়াল inside ইকোয়াল্টু). Short words need the exact letters."""
    a, b = sound_bn(word), sound_bn(text)
    if len(a) < 3: return fold(word) in fold(text)
    return any(sound_sim(a, b[i:i+n]) >= .8 for n in (len(a) - 1, len(a), len(a) + 1) for i in range(max(0, len(b) - n + 1)))

def repeats(s):
    """evaluate_models.repetition, unless the reference repeats it too under another spelling."""
    p = repetition(s["strict"]["h"], s["strict"]["r"]); return "" if p and "".join(normalized(p)).replace("ো", "") * 2 in "".join(s["norm"]["r"]).replace("ো", "") else p

def english(cid, domain, tag, ref, hyp):
    r, h, rows = strict(ref), strict(hyp), []; at = {k: hj for ri, hj in align_by_sound(r, h) for k in ri} if h else {}
    for e in english_tokens(ref):
        got = [h[j] for j in at.get(e["index"], [])]; text = " ".join(got); want = e["english"].lower().replace(" ", "")
        sim = sound_sim(sound_bn(e["token"]), sound_bn("".join(got))) if got else 0.0
        if not got: lab = "missing"
        elif any(LATIN.search(g) for g in got): lab = "latin" if want in "".join(got) or sim >= SOUNDS_ALIKE else "wrong"
        else: lab = "phonetic" if fold(e["token"]) == fold("".join(got)) or sim >= SOUNDS_ALIKE or heard_inside(e["token"], "".join(got)) else "wrong"
        rows.append(dict(id=cid, domain=domain, model=tag, word=e["token"], english=e["english"], kind=e["kind"], suffix=e["suffix"], label=lab, output=text, similarity=round(sim, 2)))
    return rows

def interval(rows, a, b, kind, by, n=5000):
    """Paired bootstrap of corpus WER(a) - WER(b), in points."""
    cell = defaultdict(lambda: [0, 0, 0]); strata = defaultdict(set)
    for x in rows:
        if x["model"] not in (a, b): continue
        key = x["id"] if by == "clips" else x["source_id"]; c = cell[key]; strata[x["domain"] if by == "clips" else ""].add(key)
        c[0 if x["model"] == a else 1] += x[f"{kind}_errors"]
        if x["model"] == a: c[2] += x[f"{kind}_words"]
    diff = lambda ks: 100 * (sum(cell[k][0] for k in ks) - sum(cell[k][1] for k in ks)) / sum(cell[k][2] for k in ks)
    groups = [sorted(s) for s in strata.values()]; rng = random.Random(42); every = [k for g in groups for k in g]
    if len(every) < 2: return diff(every), None, None, len(every)
    v = sorted(diff([rng.choice(g) for g in groups for _ in g]) for _ in range(n)); return diff(every), v[int(.025 * n)], v[int(.975 * n) - 1], len(every)

def summarize(rows, label, tag, en, sess):
    rows = [x for x in rows if x["model"] == tag]; tot = lambda k: sum(x[k] for x in rows); pct = lambda a, b: r2(100 * a / b) if b else None
    t = [x["seconds"] for x in rows if x["seconds"]]; f = [x["realtime_factor"] for x in rows if x["realtime_factor"]]; w, nw = tot("strict_words"), tot("norm_words"); n = len(rows)
    ids = {x["id"] for x in rows}; e = [x for x in en if x["model"] == tag and x["id"] in ids and x["kind"] != "loanword"]; c = Counter(x["label"] for x in e)
    return dict(model=tag, group=label, clips=n, sources=len({x["source_id"] for x in rows}), words=w,
        wer_strict=pct(tot("strict_errors"), w), wer_normalized=pct(tot("norm_errors"), nw), cer_strict=pct(tot("strict_char_errors"), tot("strict_chars")), cer_normalized=pct(tot("norm_char_errors"), tot("norm_chars")),
        sub_rate=pct(tot("norm_sub"), nw), del_rate=pct(tot("norm_del"), nw), ins_rate=pct(tot("norm_ins"), nw), strict_sub_rate=pct(tot("strict_sub"), w), strict_del_rate=pct(tot("strict_del"), w), strict_ins_rate=pct(tot("strict_ins"), w),
        clip_wer_median=r1(statistics.median(x["wer_normalized"] for x in rows)), clip_wer_p90=r1(rank([x["wer_normalized"] for x in rows], 90)), clips_perfect_pct=pct(sum(x["norm_errors"] == 0 for x in rows), n),
        empty_pct=pct(tot("empty"), n), cut_off_end_pct=pct(tot("cut_off_end"), n), cut_off_start_pct=pct(tot("cut_off_start"), n), repetition_clips=sum(bool(x["repetition"]) for x in rows), invented_clips=sum(bool(x["invented"]) for x in rows), malformed_words=tot("malformed_words"), missing_transcripts=tot("no_transcript"),
        median_s=r2(statistics.median(t)) if t else None, p90_s=r2(rank(t, 90)), p95_s=r2(rank(t, 95)), median_rtf=r2(statistics.median(f)) if f else None, overall_rtf=r2(sum(t) / tot("duration_s")) if t else None,
        load_s=sess.get("load"), peak_process_mb=sess.get("mem"), mps_driver_mb=sess.get("mps"),
        english_words=len(e), english_latin=c["latin"], english_phonetic=c["phonetic"], english_wrong=c["wrong"], english_missing=c["missing"])

def evaluate(part):
    d = RES / part; rows = list(csv.DictReader(open(need(ROOT / CFG["sets"][part]), encoding="utf-8"), delimiter="\t")); notes = {}
    if (NOTES / f"{part}.json").exists(): notes = json.load(open(NOTES / f"{part}.json", encoding="utf-8"))["clips"]
    tags = [m["tag"] for m in CFG["models"] if (d / m["tag"] / "raw.jsonl").exists()]; hyps, sess = {}, {}
    for t in tags:
        hyps[t] = {json.loads(l)["id"]: json.loads(l) for l in open(d / t / "raw.jsonl", encoding="utf-8")}      # last line wins after a retry
        s = [json.loads(l) for l in open(d / t / "sessions.jsonl", encoding="utf-8")] if (d / t / "sessions.jsonl").exists() else []
        top = lambda k: r1(max((x[k] for x in s if x.get(k)), default=None)); sess[t] = dict(load=top("load_s"), mem=top("peak_footprint_mb"), mps=top("mps_driver_mb"), sessions=s)
    table, en, audit, view, verified = [], [], [], [], []
    for m in rows:
        S = {t: score(m["reference"], hyps[t].get(m["id"], {}).get("raw", "")) for t in tags}; fam = lambda t: FAMILY[t]
        heard = defaultdict(set)     # model family -> reference word positions it got right or nearly right
        for t in tags:
            for op, R, H in S[t]["norm"]["pairs"]:
                if op in "=J" or (op == "S" and sound_sim(sound_bn(S[t]["norm"]["r"][R[0]]), sound_bn(S[t]["norm"]["h"][H[0]])) >= SOUNDS_ALIKE): heard[fam(t)] |= set(R)
        clip = {**m, "models": {}}
        for t in tags:
            e = hyps[t].get(m["id"], {}); raw = e.get("raw", ""); s, n = S[t]["strict"], S[t]["norm"]; lead, tail = ends(n); N = len(n["r"])
            others = [f for f in heard if f != fam(t)]; was_heard = lambda ix: any(len(heard[f] & set(ix)) >= 2 for f in others)
            extra = longest_extra(n); known = {w for u in tags if fam(u) != fam(t) for w in S[u]["norm"]["h"]}
            kinds = Counter()
            for op, R, H in n["pairs"]:
                if op == "S": kinds["close"if sound_sim(sound_bn(n["r"][R[0]]), sound_bn(n["h"][H[0]])) >= SOUNDS_ALIKE else "different"] += 1
            x = dict(id=m["id"], model=t, domain=m["domain"], source_id=m["source_id"], duration_s=float(m["duration_s"]), wer_strict=r1(100 * s["errors"] / max(1, s["words"])), wer_normalized=r1(100 * n["errors"] / max(1, n["words"])),
                cer_strict=r1(100 * s["char_errors"] / max(1, s["chars"])), cer_normalized=r1(100 * n["char_errors"] / max(1, n["chars"])),
                **{f"{k}_{a}": v[a] for k, v in (("strict", s), ("norm", n)) for a in ("errors", "words", "sub", "del", "ins", "char_errors", "chars")},
                norm_sub_close=kinds["close"], norm_sub_different=kinds["different"], empty=int(not s["h"]), no_transcript=int(not e or bool(e.get("error"))),
                cut_off_end=int(tail >= 3 and was_heard(range(N - tail, N))), cut_off_start=int(lead >= 3 and was_heard(range(lead))),
                repetition=repeats(S[t]), invented=" ".join(extra) if len(extra) >= 4 and sum(w in known for w in extra) <= len(extra) // 2 else "",
                malformed_words=malformed(s["h"]), token_limit_hit=int(bool(e.get("token_limit_hit"))), pieces=e.get("decode_calls"), seconds=r2(e.get("wall_s")), realtime_factor=e.get("rtf") and round(e["rtf"], 3), output=raw)
            table.append(x); words = english(m["id"], m["domain"], t, m["reference"], raw); en += words
            clip["models"][t] = {k: x[k] for k in ("wer_strict", "wer_normalized", "cer_strict", "cer_normalized", "norm_errors", "norm_del", "seconds", "realtime_factor", "cut_off_end", "cut_off_start", "repetition", "invented", "empty", "pieces", "output")}
            clip["models"][t].update(diff=[[op, " ".join(n["r"][i] for i in R), " ".join(n["h"][j] for j in H)] for op, R, H in n["pairs"]], english=[[w["word"], w["label"], w["output"]] for w in words], cuts_s=e.get("cuts_s", []))
        # ---- evidence about the reference ----
        main = [t for t in tags if t != "tugstugi_pause"]; why = []
        if len(main) == 3:
            per = []
            for t in main:
                q = S[t]["norm"]; c, k = Counter(), 0
                for op, R, H in q["pairs"]:
                    if R: k = R[-1] + 1
                    if op == "I": c["extra", q["h"][H[0]]] += 1
                    if op == "S": c["instead", q["r"][R[0]], q["h"][H[0]]] += 1
                    if op == "D": c["absent", R[0], q["r"][R[0]]] += 1
                per.append(c)
            both = per[0] & per[1] & per[2]; n_ref = len(S[main[0]]["norm"]["r"])
            ex = [k[1] for k in both.elements() if k[0] == "extra"]; su = [k[1:] for k in both if k[0] == "instead"]; ab = [k for k in both if k[0] == "absent"]
            if ex: why.append("all three models hear words the reference lacks: " + " ".join(ex))
            if su: why.append("all three models write the same other word: " + ", ".join(f"{a} -> {b}" for a, b in su))
            if len(ab) >= 2: why.append(f"reference words no model heard ({'start' if ab[0][1] == 0 else 'end' if ab[-1][1] == n_ref - 1 else 'middle'}): " + " ".join(k[2] for k in ab))
            clip["evidence_weight"] = len(ex) + (len(ab) if len(ab) >= 2 else 0) + sum(min(3, distance(a, b)) for a, b in su)
            w = [S[t]["norm"]["errors"] / max(1, n_ref) for t in main]
            agree = [1 - distance("".join(S[a]["norm"]["h"]), "".join(S[b]["norm"]["h"])) / max(1, len("".join(S[a]["norm"]["h"])), len("".join(S[b]["norm"]["h"]))) for a, b in ((main[0], main[1]), (main[0], main[2]), (main[1], main[2]))]
            if min(w) > .5 and min(agree) > .7: why.append("models agree with each other but not with the reference")
            elif min(w) > .6: why.append("every model does badly: hard audio or bad reference")
            clip["disagreement"] = round(100 * (1 - sum(agree) / 3), 1)
        flags = [f for f in m["quality_flags"].split(";") if f]; hard = [f for f in flags if f in ("text_too_long_for_audio", "text_too_short_for_audio", "repeated_words_in_text")]
        clip["reference_evidence"], clip["suspect_reference"] = why, bool(why or hard)
        if why or hard: audit.append(dict(id=m["id"], domain=m["domain"], duration_s=m["duration_s"], text_or_audio_flags=";".join(flags), model_evidence=" | ".join(why), reference=m["reference"], human_status=notes.get(m["id"], {}).get("status", "")))
        clip["english_in_reference"] = [[e["token"], e["english"], e["kind"], e["suffix"]] for e in english_tokens(m["reference"])]; view.append(clip)
        # ---- human review ----
        a = notes.get(m["id"], {}); fixed = a.get("corrected", "").strip()
        if a.get("status") == "correct" or (a.get("status") == "incorrect" and fixed):
            ref2 = fixed if a["status"] == "incorrect" else m["reference"]
            pairs = [tuple(y.strip() for y in l.split("=", 1)) for l in a.get("spellings", "").splitlines() if "=" in l]
            for t in tags: raw = hyps[t].get(m["id"], {}).get("raw", ""); verified.append((m["domain"], t, score(m["reference"], raw), score(ref2, raw, pairs), a["status"]))
    domains = list(dict.fromkeys(r["domain"] for r in rows)); sets = [("ALL", domains), *[(g, v) for g, v in GROUPS.items()], *[(x, [x]) for x in domains]]
    summary = [summarize([x for x in table if x["domain"] in v], g, t, en, sess[t]) for g, v in sets for t in tags]
    diffs = []
    for g, v in sets:
        sub = [x for x in table if x["domain"] in v]
        for a, b in (("hishab", "tugstugi"), ("hishab", "tugstugi_pause"), ("hishab", "mozilla"), ("tugstugi", "mozilla"), ("tugstugi_pause", "tugstugi")):
            if a in tags and b in tags:
                for kind in ("strict", "norm"):
                    for by in ("clips", "sources"):
                        p, lo, hi, n = interval(sub, a, b, kind, by)
                        diffs.append(dict(group=g, a=a, b=b, wer=kind, resampled=by, units=n, a_minus_b=r2(p), low=r2(lo), high=r2(hi), excludes_zero=int(lo is not None and (lo > 0 or hi < 0))))
    ver = []
    for t in tags:
        v = [x for x in verified if x[1] == t]
        if v:
            f = lambda i, k: r2(100 * sum(x[i][k]["errors"] for x in v) / sum(x[i][k]["words"] for x in v))
            ver.append(dict(model=t, clips=len(v), references_corrected=sum(x[4] == "incorrect" for x in v), strict_original=f(2, "strict"), strict_verified=f(3, "strict"), normalized_original=f(2, "norm"), normalized_verified=f(3, "norm")))
    write(d / "per_clip.csv", table); write(d / "domains.csv", summary); write(d / "differences.csv", diffs); write(d / "english_words.csv", en); write(d / "reference_audit.tsv", audit, True); write(d / "verified.csv", ver)
    names = {m["tag"]: m["name"] for m in CFG["models"]}; kinds = Counter()
    errors = {t: dict(spelling=sum(x["strict_errors"] - x["norm_errors"] for x in table if x["model"] == t), close=sum(x["norm_sub_close"] for x in table if x["model"] == t), different=sum(x["norm_sub_different"] for x in table if x["model"] == t),
                      missing=sum(x["norm_del"] for x in table if x["model"] == t), extra=sum(x["norm_ins"] for x in table if x["model"] == t)) for t in tags}
    plain = [c for c in view if any(e[2] != "loanword" for e in c["english_in_reference"])]; anyen = [c for c in view if c["english_in_reference"]]; count = lambda c, k: sum(e[2] != "loanword" or k for e in c["english_in_reference"])
    cover = dict(clips=len(view), clips_with_english=len(plain), clips_with_english_or_loanword=len(anyen), clips_with_two_or_more=sum(count(c, 0) >= 2 for c in view), clips_with_two_or_more_incl_loanwords=sum(count(c, 1) >= 2 for c in view),
                 clips_with_suffixed=sum(any(e[3] and e[2] != "loanword" for e in c["english_in_reference"]) for c in view), clips_with_suffixed_incl_loanwords=sum(any(e[3] for e in c["english_in_reference"]) for c in view),
                 english_words=sum(count(c, 0) for c in view), loanwords=sum(count(c, 1) - count(c, 0) for c in view))
    json.dump(dict(set=part, models=names, summary=summary, differences=diffs, errors=errors, coverage=cover, verified=ver, clips=view), open(d / "dashboard.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(f"== {part}: {len(rows)} clips, {len(audit)} references to check, {len(notes)} reviewed")
    for x in summary:
        if x["group"] in ("ALL", *domains): print(f"{x['group'][:20]:20s} {x['model']:15s} WER strict {x['wer_strict']:5.1f}  norm {x['wer_normalized']:5.1f}  CER {x['cer_normalized']:5.1f}  S/D/I {x['sub_rate']}/{x['del_rate']}/{x['ins_rate']}  cut {x['cut_off_end_pct']}  EN ok {x['english_latin']}+{x['english_phonetic']} wrong {x['english_wrong']} miss {x['english_missing']}  {x['median_s']}s rtf {x['overall_rtf']}")
    for x in diffs:
        if x["group"] == "ALL" and x["wer"] == "norm": print(f"  {x['a']} - {x['b']} ({x['resampled']}, {x['units']}): {x['a_minus_b']} [{x['low']}, {x['high']}]")
    for x in ver: print("  verified", x)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("--set", choices=list(CFG["sets"]))
    ap.add_argument("--holdout-i-have-frozen-the-config", action="store_true", dest="frozen"); a = ap.parse_args()
    if a.set == "holdout" and not a.frozen: sys.exit("The holdout set is locked. See --help.")
    for p in [a.set] if a.set else ["dev", "joined"]:
        if (RES / p).exists(): evaluate(p)
