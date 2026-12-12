"use strict";
// Everything is built with textContent: transcripts are never treated as HTML.
const $ = id => document.getElementById(id);
function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "style") for (const [a, b] of Object.entries(v)) n.style.setProperty(a, b);
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (k in n && k !== "list") n[k] = v; else n.setAttribute(k, v);
  }
  n.append(...kids.flat(Infinity).filter(x => x != null)); return n;
}
const DOMAIN = { drama_series: "Drama", celebrity_interview: "Interview", class_lecture: "Lecture", political_talkshow: "Talk show", television_news: "News" };
const label = g => g === "ALL" ? "All clips" : DOMAIN[g] || g[0].toUpperCase() + g.slice(1);
const color = m => `var(--m-${m})`;
const num = (v, d = 1) => v == null || v === "" ? "–" : Number(v).toFixed(d);
let D, current = null, dirty = false, shown = [], revealed = new Set(), speed = 1;
const f = { domain: "", model: "", sort: "order", show: "all", review: false };
const store = { get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private mode */ } } };

async function load(keep) {
  const r = await fetch("/api/data?set=" + $("set").value); const d = await r.json();
  if (!r.ok) { $("message").textContent = d.error; return; }
  D = d; $("message").textContent = ""; if (!keep) current = null;
  overview(); filters(); list(); progress();
}
function progress() {
  const n = D.clips.filter(c => (D.notes[c.id] || {}).status).length;
  $("progress").textContent = `${n} of ${D.clips.length} references reviewed`;
}

// ---------- overview ----------
const card = (title, hint, wide, ...kids) => el("section", { className: "card" + (wide ? " wide" : "") }, el("h2", { textContent: title }), el("p", { className: "hint", textContent: hint }), ...kids);
const dot = m => el("i", { className: "dot", style: { background: color(m) } });
const name = m => el("span", {}, dot(m), D.models[m]);
function table(head, rows, left = 1) {
  return el("div", { className: "scroll" }, el("table", {}, el("thead", {}, el("tr", {}, head.map((h, i) => el("th", { className: i < left ? "l" : "", scope: "col" }, h)))),
    el("tbody", {}, rows.map(r => el("tr", {}, r.map((c, i) => el("td", { className: i < left ? "l" : "" }, c ?? "–")))))));
}
function bars(rows, max, unit, digits = 1) {   // rows: [model, value, tooltip]
  return rows.map(([m, v, tip]) => el("div", { className: "bar", title: tip || `${D.models[m]}: ${num(v, digits)}${unit}` }, name(m),
    el("span", { className: "track" }, el("i", { className: "fill", style: { width: `${80 * (v || 0) / max}%`, background: color(m) } }), num(v, digits) + unit)));
}
function overview() {
  const all = D.summary.filter(s => s.group === "ALL"), by = (g, m) => D.summary.find(s => s.group === g && s.model === m), ms = all.map(s => s.model), o = $("overview");
  const groups = [...new Set(D.summary.map(s => s.group))]; o.replaceChildren();
  if (D.set === "joined") o.append(card("Side test, not the main result", "Neighbouring clips put back together with artificial 0.4–1.2 s pauses, to test pause splitting. The speech is real, the pauses are not.", true));
  if (all.some(s => s.missing_transcripts)) o.append(card("Unfinished run", "Some transcripts are missing and count as fully deleted: " + all.filter(s => s.missing_transcripts).map(s => `${D.models[s.model]} ${s.missing_transcripts}`).join(", "), true));
  o.append(card("Models", "Error rates in percent, lower is better. Normalized ignores spelling variants of the same sound and word spacing. Times are for a whole finished clip, not live dictation.", true,
    table(["Model", "WER strict", "WER normalized", "CER normalized", "Wrong word", "Missing", "Extra", "Perfect clips", "Cut off at end", "Repeats", "Invented", "Empty", "Median s", "P90 s", "P95 s", "Time ÷ audio", "Load s", "Process MB"],
      all.map(s => [name(s.model), num(s.wer_strict), num(s.wer_normalized), num(s.cer_normalized), num(s.sub_rate), num(s.del_rate), num(s.ins_rate), num(s.clips_perfect_pct) + "%", num(s.cut_off_end_pct) + "%", s.repetition_clips, s.invented_clips, num(s.empty_pct) + "%", num(s.median_s, 2), num(s.p90_s, 2), num(s.p95_s, 2), num(s.overall_rtf, 2), num(s.load_s), num(s.peak_process_mb, 0)])),
    el("p", { className: "hint", textContent: "Mozilla's process memory is far too low: the Neural Engine's memory is not counted in the process." })));
  if (D.verified.length) o.append(card("With your verified references", `Only the clips you marked correct, or incorrect with a corrected text. Same clips in every column.`, true,
    table(["Model", "Clips", "References corrected", "Strict, original", "Strict, verified", "Normalized, original", "Normalized, verified"], D.verified.map(v => [name(v.model), v.clips, v.references_corrected, num(v.strict_original), num(v.strict_verified), num(v.normalized_original), num(v.normalized_verified)]))));
  const top = k => Math.max(...all.map(s => s[k] || 0));
  o.append(card("Word error rate", "All clips, percent.", false,
    el("div", { className: "group", textContent: "Normalized" }), bars(all.map(s => [s.model, s.wer_normalized]), top("wer_strict"), "%"), el("div", { className: "group", textContent: "Strict" }), bars(all.map(s => [s.model, s.wer_strict]), top("wer_strict"), "%")));
  o.append(card("Character error rate", "All clips, percent.", false,
    el("div", { className: "group", textContent: "Normalized" }), bars(all.map(s => [s.model, s.cer_normalized]), top("cer_strict"), "%"), el("div", { className: "group", textContent: "Strict" }), bars(all.map(s => [s.model, s.cer_strict]), top("cer_strict"), "%")));
  const gmax = Math.max(...D.summary.map(s => s.wer_normalized));
  o.append(card("By domain", "Normalized word error rate, percent. Small domains are rough: see the clip and recording counts.", false,
    groups.filter(g => DOMAIN[g]).map(g => [el("div", { className: "group", textContent: `${label(g)} (${by(g, ms[0]).clips} clips, ${by(g, ms[0]).sources} recording${by(g, ms[0]).sources > 1 ? "s" : ""})` }), bars(ms.map(m => [m, by(g, m).wer_normalized]), gmax, "%")])));
  const smax = Math.max(...all.map(s => s.p95_s || 0));
  o.append(card("Speed", "Seconds per whole clip, after warm-up, without loading. Other apps were open and the Mac was swapping.", false,
    [["Median", "median_s"], ["95th percentile", "p95_s"]].map(([t, k]) => [el("div", { className: "group", textContent: t }), bars(all.map(s => [s.model, s[k]]), smax, " s", 2)])));
  const parts = [["spelling", "Spelling or spacing only", "--e1"], ["close", "Close-sounding wrong word", "--e2"], ["different", "Different word", "--e3"], ["missing", "Missing word", "--e4"], ["extra", "Extra word", "--e5"]], emax = Math.max(...ms.map(m => parts.reduce((a, p) => a + D.errors[m][p[0]], 0)));
  o.append(card("What kind of errors", "Number of strict word errors. “Close-sounding” comes from a sound matcher and is an estimate.", false, el("div", { className: "legend" }, parts.map(p => el("span", {}, el("i", { className: "dot", style: { background: `var(${p[2]})` } }), p[1]))),
    ms.map(m => { const t = parts.reduce((a, p) => a + D.errors[m][p[0]], 0); return el("div", { className: "bar" }, el("span", {}, D.models[m]), el("span", { className: "track stack" }, parts.map(p => el("i", { className: "fill", title: `${p[1]}: ${D.errors[m][p[0]]}`, style: { width: `${85 * D.errors[m][p[0]] / emax}%`, background: `var(${p[2]})` } })), el("span", { textContent: t }))); }),
    table(["Model", ...parts.map(p => p[1])], ms.map(m => [D.models[m], ...parts.map(p => D.errors[m][p[0]])]))));
  const c = D.coverage;
  o.append(card("English words", "Estimate. English is found with a hand-made word list and compared by sound. The references write all English in Bengali letters. Everyday loanwords (office, sir, doctor) are counted apart.", false,
    table(["In the references", "English only", "With loanwords"], [["Clips with English", c.clips_with_english, c.clips_with_english_or_loanword], ["Clips with two or more", c.clips_with_two_or_more, c.clips_with_two_or_more_incl_loanwords], ["Clips with a Bengali ending on it", c.clips_with_suffixed, c.clips_with_suffixed_incl_loanwords], ["Words", c.english_words, c.english_words + c.loanwords]]),
    el("div", { className: "group", textContent: "What the models wrote for the English words" }),
    table(["Model", "Latin letters", "Right sound, Bengali letters", "Wrong", "Missing"], all.map(s => [name(s.model), s.english_latin, s.english_phonetic, s.english_wrong, s.english_missing]))));
  o.append(card("Are the differences real?", "First model minus second, normalized WER in points. Negative means the first is better. “By recording” is the honest interval, because clips from one show are alike. If the range includes 0, the difference is not established.", true,
    table(["Group", "Comparison", "Difference", "95% range, by clip", "95% range, by recording", "Recordings"], D.differences.filter(x => x.wer === "norm" && x.resampled === "clips").map(x => {
      const s = D.differences.find(y => y.group === x.group && y.a === x.a && y.b === x.b && y.wer === "norm" && y.resampled === "sources");
      return [label(x.group), `${D.models[x.a]} − ${D.models[x.b]}`, num(x.a_minus_b), `${num(x.low)} to ${num(x.high)}`, s.low == null ? "one recording" : `${num(s.low)} to ${num(s.high)}`, s.units]; }), 2)));
}

// ---------- clips ----------
const worst = c => f.model ? c.models[f.model].wer_normalized : Math.max(...Object.values(c.models).map(m => m.wer_normalized));
const SHOW = { all: ["All clips", () => true], first: ["Suggested first", c => D.review_first[c.id]], todo: ["Not reviewed yet", c => !(D.notes[c.id] || {}).status], done: ["Reviewed", c => (D.notes[c.id] || {}).status],
  suspect: ["Suspected bad reference", c => c.suspect_reference], english: ["Has English", c => c.english_in_reference.length],
  missing: ["Missing speech", c => Object.entries(c.models).some(([m, x]) => (!f.model || m === f.model) && (x.empty || x.cut_off_end || x.cut_off_start || x.norm_del >= 3))] };
const SORT = { order: "Dataset order", error: "Highest error", disagree: "Most disagreement" };
function choice(text, key, options) {
  return el("label", {}, text, el("select", { onchange: e => { if (!leave()) { e.target.value = f[key]; return; } f[key] = e.target.value; list(); } }, options.map(([v, t]) => el("option", { value: v, selected: f[key] === v }, t))));
}
function filters() {
  $("filters").replaceChildren(choice("Show", "show", Object.entries(SHOW).map(([k, v]) => [k, v[0]])), choice("Domain", "domain", [["", "All"], ...[...new Set(D.clips.map(c => c.domain))].map(d => [d, label(d)])]),
    choice("Model", "model", [["", "All"], ...Object.entries(D.models).filter(([m]) => D.clips[0].models[m])]), choice("Sort", "sort", Object.entries(SORT)),
    el("label", { title: "Hides what the models wrote, their scores and the hints until you have judged the reference" }, el("input", { type: "checkbox", checked: f.review, onchange: e => { if (!leave()) { e.target.checked = f.review; return; } f.review = e.target.checked; store.set("review", f.review ? "1" : ""); list(); } }), "Review mode (hide model output first)"));
}
function list() {
  shown = D.clips.filter(c => (!f.domain || c.domain === f.domain) && SHOW[f.show][1](c));
  if (f.sort === "error") shown.sort((a, b) => worst(b) - worst(a));
  if (f.sort === "disagree") shown.sort((a, b) => (b.disagreement || 0) - (a.disagreement || 0));
  if (!shown.some(c => c.id === current)) current = shown[0]?.id ?? null;
  $("list").replaceChildren(...shown.map(c => el("li", {}, el("button", { "aria-current": String(c.id === current), onclick: () => open(c.id) }, el("span", {}, c.id.replace("bs_", "")),
    el("small", {}, f.review ? `${num(c.duration_s)} s` : `${num(worst(c), 0)}%`), el("small", { title: "Reviewed" }, (D.notes[c.id] || {}).status ? "✓" : " ")))));
  if (!shown.length) $("list").replaceChildren(el("li", { style: { padding: "10px" } }, "No clips match these filters."));
  clip();
}
function leave() { return !dirty || confirm("This clip has unsaved changes. Leave without saving?") && !(dirty = false); }
function open(id) { if (id === current || !leave()) return; current = id; list(); document.querySelector("#list [aria-current=true]")?.scrollIntoView({ block: "nearest" }); scrollTo(0, 0); }
function step(n) { const i = shown.findIndex(c => c.id === current) + n; if (shown[i]) open(shown[i].id); }
function diff(ops) {
  return el("p", { className: "bn", lang: "bn" }, ops.flatMap(([op, r, h]) => [op === "=" || op === "J" ? h : op === "S" ? el("span", { className: "w S", title: `reference: ${r}` }, el("s", {}, r), h) : op === "D" ? el("span", { className: "w D", title: "missing" }, r) : el("span", { className: "w I", title: "extra" }, h), " "]));
}
function order(c) {   // review mode: same shuffled order for a clip every time, so names give nothing away
  const ms = Object.keys(c.models); if (!f.review) return ms;
  const h = s => [...s].reduce((a, x) => Math.imul(a ^ x.charCodeAt(0), 16777619) >>> 0, 2166136261); return ms.sort((a, b) => h(c.id + a) - h(c.id + b));
}
function clip(draft) {
  const c = D.clips.find(x => x.id === current), box = $("clip"); dirty = !!draft?.dirty; if (!c) { box.replaceChildren(); return; }
  const note = { status: "", corrected: "", spellings: "", english: "", preferred: "", notes: "", ...D.notes[c.id], ...draft?.note }, hidden = f.review && !revealed.has(c.id), set = (k, v) => { note[k] = v; dirty = true; state.textContent = "Not saved"; };
  const audio = el("audio", { controls: true, preload: "auto", src: `/audio/${c.id}.wav` }); audio.playbackRate = speed;
  const speeds = [0.5, 0.75, 1, 1.25, 1.5].map(v => el("button", { className: v === speed ? "on" : "", onclick: e => { speed = v; audio.playbackRate = v; speeds.forEach(b => b.classList.toggle("on", b === e.target)); } }, v + "×"));
  const state = el("span", { className: "hint" }, dirty ? "Not saved" : note.updated ? "Saved " + note.updated : "");
  const save = async next => {
    const r = await fetch("/api/note", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ set: D.set, id: c.id, note: Object.fromEntries(["status", "corrected", "spellings", "english", "preferred", "notes"].map(k => [k, note[k]])) }) }).catch(() => null);
    if (!r || !r.ok) { state.textContent = "Not saved. Is the dashboard server still running?"; return; }
    D.notes[c.id] = { ...note, updated: (await r.json()).updated }; dirty = false; progress();
    const i = shown.findIndex(x => x.id === c.id), to = shown[i + 1]; if (next && to) current = to.id; list(); if (next) scrollTo(0, 0);
  };
  const radio = (key, options) => { const b = options.map(([v, t]) => el("button", { className: note[key] === v ? "on" : "", "aria-pressed": String(note[key] === v), onclick: () => { set(key, note[key] === v ? "" : v); b.forEach((x, i) => { const on = note[key] === options[i][0]; x.classList.toggle("on", on); x.setAttribute("aria-pressed", String(on)); }); if (key === "status") fix.hidden = note.status !== "incorrect"; } }, t)); return el("div", { className: "row" }, b); };
  const area = (key, title, help, bn, start) => el("label", { className: "field" }, el("span", {}, title, " ", el("small", {}, help)), el("textarea", { className: bn ? "bn" : "", value: note[key] || start || "", oninput: e => set(key, e.target.value) }));
  const fix = area("corrected", "What is really said", "Write every word you hear, as spoken. The original stays untouched.", true, c.reference); fix.hidden = note.status !== "incorrect";
  fix.querySelector("textarea").addEventListener("focus", e => { if (!note.corrected) set("corrected", e.target.value); });
  const ms = order(c), letter = m => f.review ? "Output " + "ABCD"[ms.indexOf(m)] : D.models[m];
  box.replaceChildren(
    el("section", { className: "card" }, el("div", { className: "row" }, el("h2", {}, c.id), el("span", { className: "tag" }, label(c.domain)), el("span", { className: "tag" }, `${num(c.duration_s)} s`), el("span", { className: "tag", title: "Source recording" }, c.source_id),
      hidden ? null : (c.quality_flags || "").split(";").filter(Boolean).map(x => el("span", { className: "tag" }, x.replaceAll("_", " ")))),
      el("div", { className: "row", style: { margin: "10px 0" } }, audio, speeds), el("h3", {}, "Original reference"), el("p", { className: "bn", lang: "bn" }, c.reference),
      D.review_first[c.id] && !hidden ? el("p", { className: "hint" }, "Suggested because: " + D.review_first[c.id]) : null,
      !hidden && c.reference_evidence.length ? el("p", { className: "hint" }, "Reason to check this reference: " + c.reference_evidence.join("; ") + ". Models agreeing is a hint, not proof.") : null,
      c.english_in_reference.length ? el("p", { className: "hint" }, "English found by the word list: " + c.english_in_reference.map(e => `${e[0]} (${e[1]}${e[2] === "loanword" ? ", everyday loanword" : ""})`).join(", ")) : null),
    el("section", { className: "card", style: { display: "grid", gap: "12px" } }, el("h2", {}, "Your review"), el("div", { className: "field" }, el("span", {}, "Does the reference match the audio?"), radio("status", [["correct", "Correct"], ["incorrect", "Incorrect"], ["unsure", "Can't tell"]])), fix,
      el("div", { className: "two" }, area("spellings", "Spellings that are just as good", "one per line: reference = also fine", true), area("english", "English words you hear", "one per line, e.g. মিটিং = meeting", true)), area("notes", "Notes", "", false)),
    hidden ? el("section", { className: "card row" }, el("span", {}, "Model output is hidden so it can't influence you."), el("button", { onclick: () => { revealed.add(c.id); clip({ note, dirty }); } }, "Show model output (R)")) :
      el("section", { className: "card", style: { display: "grid", gap: "14px" } }, el("div", {}, el("h2", {}, "Model output"), el("p", { className: "hint" }, "Red: wrong word (the struck text is the reference) or missing word. Blue: extra word. Spelling variants of the same sound are not marked.")),
        ms.map(m => { const x = c.models[m]; return el("div", { className: "out", style: f.review ? {} : { "border-color": color(m) } }, el("div", { className: "row" }, el("b", {}, letter(m)), el("span", {}, `WER ${num(x.wer_normalized, 0)}% (strict ${num(x.wer_strict, 0)}%)`), el("span", {}, `CER ${num(x.cer_normalized, 0)}%`), f.review ? null : el("span", {}, `${num(x.seconds, 2)} s`),
          x.cut_off_end ? el("span", { className: "tag" }, "cut off at end") : null, x.cut_off_start ? el("span", { className: "tag" }, "start missing") : null, x.repetition ? el("span", { className: "tag" }, "repeats") : null, x.invented ? el("span", { className: "tag" }, "invented words") : null, !f.review && x.cuts_s.length ? el("span", { className: "tag" }, `cut at ${x.cuts_s.join(", ")} s`) : null),
          x.empty ? el("p", { className: "hint" }, "Nothing was written.") : diff(x.diff)); }),
        el("div", { className: "field" }, el("span", {}, "Best output"), radio("preferred", [...ms.map(m => [m, letter(m)]), ["tie", "Equally good"], ["none", "None is usable"]]))),
    el("div", { className: "row" }, el("button", { onclick: () => step(-1) }, "← Previous"), el("button", { onclick: () => step(1) }, "Next →"), el("button", { className: "on", onclick: () => save(true) }, "Save and next (⌘↵)"), el("button", { onclick: () => save(false) }, "Save"), state, el("span", { className: "hint" }, "Keys: space plays, R reveals, J and K move")));
  clip.save = save; clip.audio = audio;
}
document.addEventListener("keydown", e => {
  if ($("clips").hidden || !D) return;
  if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); clip.save?.(true); return; }
  if (/^(TEXTAREA|INPUT|SELECT|BUTTON|AUDIO)$/.test(e.target.tagName) && !(e.target.tagName === "BUTTON" && e.key !== " ") || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === " ") { e.preventDefault(); const a = clip.audio; a && (a.paused ? a.play() : a.pause()); }
  if (e.key === "r") [...document.querySelectorAll("#clip button")].find(b => b.textContent.startsWith("Show model"))?.click();
  if (e.key === "j") step(1); if (e.key === "k") step(-1);
});
function tab(t) { for (const x of ["overview", "clips"]) { $(x).hidden = x !== t; $("tab-" + x).classList.toggle("on", x === t); } location.hash = t; }
$("tab-overview").onclick = () => tab("overview"); $("tab-clips").onclick = () => tab("clips");
$("set").onchange = e => { if (!leave()) { e.target.value = D.set; return; } revealed.clear(); load(); };
$("recompute").onclick = async e => {
  if (!leave()) return; e.target.disabled = true; $("message").textContent = "Scoring again. This takes up to a minute.";
  const r = await fetch("/api/recompute", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ set: D.set }) }).then(x => x.json()).catch(() => ({ ok: false, log: "no answer from the server" }));
  e.target.disabled = false; if (r.ok) { await load(true); $("message").textContent = "Scores updated."; } else $("message").textContent = "Scoring failed: " + r.log;
};
window.addEventListener("beforeunload", e => { if (dirty) e.preventDefault(); });
f.review = store.get("review") === "1"; tab(location.hash === "#clips" ? "clips" : "overview"); load();
