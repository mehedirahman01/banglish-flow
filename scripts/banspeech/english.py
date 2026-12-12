"""Finds English words written in Bengali letters, using a hand-made word list.

bench/data/banspeech_english.tsv: stem, english, kind. kind is
  english   a plain English word (এক্সপেরিয়েন্স)
  loanword  English origin, but normal everyday Bengali (টেলিভিশন, ডাক্তার). Reported separately.
  name      brand or abbreviation
A token matches when it equals a stem or is a stem plus a common Bengali ending. The list was made by
reading the transcripts, so counts are estimates and words nobody listed are missed.
"""
import csv, re, unicodedata
from pathlib import Path
from textnorm import strict
LIST = Path(__file__).resolve().parents[2] / "bench/data/banspeech_english.tsv"
EXACT_ONLY = {"ফেল", "বাস", "ফর", "টু", "সো", "ডে", "পাস"}     # with an ending these look like Bengali words (ফেলে, বাসর)
ENDINGS = ("গুলোকে গুলোর গুলোতে গুলো গুলার গুলা গুলি টাকে টাতে টার টাই টাও টা টির টিকে টি রাও দেরকে দের রা েরই েরও ের য়ের য়ে কেই কেও কে তেই তেও তে র ে য় ই ও").split()

def load():
    if not LIST.exists(): return {}
    return {unicodedata.normalize("NFC", r["stem"]): r for r in csv.DictReader(open(LIST, encoding="utf-8"), delimiter="\t")}
WORDS = load()

def english_tokens(text):
    """[{index, token, stem, english, kind, suffix}] for a transcript."""
    out = []
    for i, w in enumerate(strict(text)):
        if re.search("[a-z]", w): out.append(dict(index=i, token=w, stem=w, english=w, kind="english", suffix="")); continue
        for e in ("",) + tuple(unicodedata.normalize("NFC", x) for x in ENDINGS):
            s = w[:len(w) - len(e)] if e else w
            if w.endswith(e) and s in WORDS and not (e and s in EXACT_ONLY):
                r = WORDS[s]; out.append(dict(index=i, token=w, stem=s, english=r["english"], kind=r["kind"], suffix=e)); break
    return out
