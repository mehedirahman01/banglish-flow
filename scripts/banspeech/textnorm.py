"""Text rules and scoring shared by the BanSpeech scripts. Standard library only.

STRICT      Same rule as scripts/evaluate_models.py: Unicode NFC, lower case, punctuation and
            symbols dropped, zero-width characters dropped, split on spaces. Nothing else.
NORMALIZED  STRICT plus the spelling rules below, applied to reference AND prediction:
              1. digits are written out as Bengali words (৪৭ -> সাতচল্লিশ)
              2. letters that sound the same are merged: ী=ি  ূ=ু  ণ=ন  ষ=শ  য=জ  ৎ=ত  ঙ=ং
              3. chandrabindu and visarga are dropped (চাঁদ=চাদ, দুঃখ=দুখ)
              4. a final ো is dropped (ভালো=ভাল, কোনো=কোন)
              5. word joins are free: "যায় না" = "যায়না" (only if the letters are identical)
            These can merge a few real word pairs (কি/কী, কোন/কোনো), so NORMALIZED is slightly
            generous. ড়/র, স/শ, and spoken/written forms (করতেছি/করছি) are NOT merged: they are errors.
"""
import re, unicodedata

ONES = ("শূন্য এক দুই তিন চার পাঁচ ছয় সাত আট নয় দশ এগারো বারো তেরো চৌদ্দ পনেরো ষোলো সতেরো আঠারো উনিশ বিশ একুশ বাইশ তেইশ চব্বিশ পঁচিশ "
        "ছাব্বিশ সাতাশ আটাশ ঊনত্রিশ ত্রিশ একত্রিশ বত্রিশ তেত্রিশ চৌত্রিশ পঁয়ত্রিশ ছত্রিশ সাঁইত্রিশ আটত্রিশ ঊনচল্লিশ চল্লিশ একচল্লিশ বিয়াল্লিশ "
        "তেতাল্লিশ চুয়াল্লিশ পঁয়তাল্লিশ ছেচল্লিশ সাতচল্লিশ আটচল্লিশ ঊনপঞ্চাশ পঞ্চাশ একান্ন বায়ান্ন তিপ্পান্ন চুয়ান্ন পঞ্চান্ন ছাপ্পান্ন সাতান্ন "
        "আটান্ন ঊনষাট ষাট একষট্টি বাষট্টি তেষট্টি চৌষট্টি পঁয়ষট্টি ছেষট্টি সাতষট্টি আটষট্টি ঊনসত্তর সত্তর একাত্তর বাহাত্তর তিয়াত্তর চুয়াত্তর "
        "পঁচাত্তর ছিয়াত্তর সাতাত্তর আটাত্তর ঊনআশি আশি একাশি বিরাশি তিরাশি চুরাশি পঁচাশি ছিয়াশি সাতাশি আটাশি ঊননব্বই নব্বই একানব্বই বিরানব্বই "
        "তিরানব্বই চুরানব্বই পঁচানব্বই ছিয়ানব্বই সাতানব্বই আটানব্বই নিরানব্বই").split()
assert len(ONES) == 100, len(ONES)

def number(n):
    if n < 100: return [ONES[n]]
    if 1100 <= n < 2000: h, r = divmod(n, 100); return [ONES[h], "শ"] + (number(r) if r else [])   # years: উনিশ শ একাত্তর
    for size, name in ((10**7, "কোটি"), (10**5, "লাখ"), (1000, "হাজার"), (100, "শ")):
        if n >= size: h, r = divmod(n, size); return number(h) + [name] + (number(r) if r else [])

def strict(s):
    s = unicodedata.normalize("NFC", s or "").lower().replace("’", "'").replace("‘", "'")
    s = "".join(c if c == "'" else " " if unicodedata.category(c)[0] in "PS" else "" if unicodedata.category(c) == "Cf" else c for c in s)
    return [w for w in (w.strip("'") for w in s.split()) if w]

SAME = str.maketrans({"ী": "ি", "ূ": "ু", "ঈ": "ই", "ঊ": "উ", "ণ": "ন", "ষ": "শ", "ৎ": "ত", "ঙ": "ং", "ঁ": None, "ঃ": None})

def fold(w):
    w = re.sub("য(?!়)", "জ", w.translate(SAME))     # য় (with nukta) is a different sound
    w = re.sub("্জ", "্য", w)                        # keep the ya-phala sign
    return w[:-1] if len(w) > 2 and w.endswith("ো") else w

def normalized(s):
    s = re.sub(r"(?<=\d)[,،](?=\d)", "", unicodedata.normalize("NFC", s or ""))
    out = []
    for w in strict(s):
        m = re.match(r"^(\d{1,9})(\D*)$", w)          # \d also matches ০-৯; int() reads them
        if m: p = number(int(m[1])); p[-1] += m[2]; out += p
        else: out.append(w)
    return [x for x in map(fold, out) if x]

def align(r, h, free_joins=False):
    """Levenshtein alignment. Returns [(op, [ref idx], [hyp idx])], op in = S D I J (J: free join, no error)."""
    n, m = len(r), len(h); D = [[0] * (m + 1) for _ in range(n + 1)]; B = [[None] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            if not i and not j: continue
            c = []
            if i and j: c.append((D[i-1][j-1] + (r[i-1] != h[j-1]), 0, 1, 1))
            if i: c.append((D[i-1][j] + 1, 1, 1, 0))
            if j: c.append((D[i][j-1] + 1, 2, 0, 1))
            if free_joins:
                for a, b in ((1, 2), (2, 1), (1, 3), (3, 1)):
                    if i >= a and j >= b and "".join(r[i-a:i]) == "".join(h[j-b:j]): c.append((D[i-a][j-b], 3, a, b))
            D[i][j], _, a, b = min(c); B[i][j] = (a, b)
    out, i, j = [], n, m
    while i or j:
        a, b = B[i][j]; R, H = list(range(i - a, i)), list(range(j - b, j)); i -= a; j -= b
        out.append(("I" if not a else "D" if not b else "J" if a + b > 2 else "=" if r[R[0]] == h[H[0]] else "S", R, H))
    return out[::-1]

def counts(pairs):
    c = {"sub": 0, "del": 0, "ins": 0}
    for op, _, _ in pairs:
        if op in "SDI": c[{"S": "sub", "D": "del", "I": "ins"}[op]] += 1
    return c

def distance(a, b):
    """Character edit distance."""
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1): q.append(min(p[j-1] + (x != y), p[j] + 1, q[-1] + 1))
        p = q
    return p[-1]
