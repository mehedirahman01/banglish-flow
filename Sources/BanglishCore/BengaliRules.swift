import Foundation

/// Layer 3 of the romanizer: letter-by-letter rules that turn one Bangla word
/// into chat-style Banglish ("ache", "amar", "korchi").
///
/// Only used for words that the user dictionary, the English table and the
/// common-word table don't cover, so it aims for "readable", not perfect.
public enum BengaliRules {

    // MARK: Letter tables

    static let consonants: [Unicode.Scalar: String] = [
        "\u{0995}": "k",  "\u{0996}": "kh", "\u{0997}": "g",  "\u{0998}": "gh", "\u{0999}": "ng",
        "\u{099A}": "ch", "\u{099B}": "ch", "\u{099C}": "j",  "\u{099D}": "jh", "\u{099E}": "n",
        "\u{099F}": "t",  "\u{09A0}": "th", "\u{09A1}": "d",  "\u{09A2}": "dh", "\u{09A3}": "n",
        "\u{09A4}": "t",  "\u{09A5}": "th", "\u{09A6}": "d",  "\u{09A7}": "dh", "\u{09A8}": "n",
        "\u{09AA}": "p",  "\u{09AB}": "f",  "\u{09AC}": "b",  "\u{09AD}": "bh", "\u{09AE}": "m",
        "\u{09AF}": "j",  "\u{09B0}": "r",  "\u{09B2}": "l",  "\u{09B6}": "sh", "\u{09B7}": "sh",
        "\u{09B8}": "s",  "\u{09B9}": "h",
        "\u{09DC}": "r",  "\u{09DD}": "rh", "\u{09DF}": "y",   // ড় ঢ় য়
    ]

    static let independentVowels: [Unicode.Scalar: String] = [
        "\u{0985}": "o", "\u{0986}": "a", "\u{0987}": "i", "\u{0988}": "i", "\u{0989}": "u",
        "\u{098A}": "u", "\u{098B}": "ri", "\u{098F}": "e", "\u{0990}": "oi", "\u{0993}": "o",
        "\u{0994}": "ou",
    ]

    static let vowelSigns: [Unicode.Scalar: String] = [
        "\u{09BE}": "a", "\u{09BF}": "i", "\u{09C0}": "i", "\u{09C1}": "u", "\u{09C2}": "u",
        "\u{09C3}": "ri", "\u{09C7}": "e", "\u{09C8}": "oi", "\u{09CB}": "o", "\u{09CC}": "ou",
    ]

    static let virama: Unicode.Scalar = "\u{09CD}"
    static let anusvara: Unicode.Scalar = "\u{0982}"     // ং
    static let visarga: Unicode.Scalar = "\u{0983}"      // ঃ
    static let chandrabindu: Unicode.Scalar = "\u{0981}" // ঁ
    static let khandaTa: Unicode.Scalar = "\u{09CE}"     // ৎ
    static let ya: Unicode.Scalar = "\u{09AF}"           // য (as য-ফলা)
    static let ba: Unicode.Scalar = "\u{09AC}"           // ব (as ব-ফলা)
    static let shortA: Unicode.Scalar = "\u{0985}"       // অ
    static let aaSign: Unicode.Scalar = "\u{09BE}"       // া

    /// True if the string contains any Bangla letter.
    public static func containsBangla(_ s: String) -> Bool {
        s.unicodeScalars.contains { (0x0980...0x09FF).contains($0.value) }
    }

    /// Bangla digits ০-৯ to ASCII 0-9. Leaves everything else alone.
    public static func asciiDigits(_ s: String) -> String {
        String(String.UnicodeScalarView(s.unicodeScalars.map { sc in
            if (0x09E6...0x09EF).contains(sc.value) {
                return Unicode.Scalar(sc.value - 0x09E6 + 0x30)!
            }
            return sc
        }))
    }

    /// Composes ড + ় into ড় (and the same for ঢ, য) and joins split vowel signs
    /// (ে + া into ো, ে + ৗ into ৌ) so lookups see one letter.
    static func normalize(_ word: String) -> [Unicode.Scalar] {
        let nukta: UInt32 = 0x09BC
        var out: [Unicode.Scalar] = []
        for sc in word.unicodeScalars {
            if sc.value == nukta, let last = out.last {
                switch last.value {
                case 0x09A1: out[out.count - 1] = "\u{09DC}"; continue
                case 0x09A2: out[out.count - 1] = "\u{09DD}"; continue
                case 0x09AF: out[out.count - 1] = "\u{09DF}"; continue
                default: break
                }
            }
            if sc.value == nukta { continue }                       // stray nukta: drop
            if out.last?.value == 0x09C7 {
                if sc.value == 0x09BE { out[out.count - 1] = "\u{09CB}"; continue }
                if sc.value == 0x09D7 { out[out.count - 1] = "\u{09CC}"; continue }
            }
            out.append(sc)
        }
        return out
    }

    // MARK: Syllable units

    /// One consonant cluster with its vowel, or a lone vowel, or a passthrough sign.
    struct Unit {
        enum Kind { case syllable, literal }
        var kind: Kind
        var consonants: String = ""   // "" for an independent vowel
        var vowel: String? = nil      // nil = inherent vowel, decided later
        var isConjunct = false
        var literal: String = ""
    }

    static func units(_ s: [Unicode.Scalar]) -> [Unit] {
        var units: [Unit] = []
        var i = 0
        let n = s.count
        while i < n {
            let c = s[i]
            if let first = consonants[c] {
                var parts = [first]
                i += 1
                // Conjuncts: consonant + virama + consonant ...
                while i + 1 < n, s[i] == virama, let next = consonants[s[i + 1]] {
                    if s[i + 1] == ya {
                        parts.append("y")          // য-ফলা: ব্যস্ত -> bysto
                    } else if s[i + 1] == ba {
                        parts.append("")           // ব-ফলা is mostly silent: স্বামী -> sami
                    } else {
                        parts.append(next)
                    }
                    i += 2
                }
                var cons = parts.joined()
                // Common conjuncts with special chat spellings.
                if parts.count > 1 && parts[0] == "k" && parts[1] == "sh" {
                    cons = "kh" + parts.dropFirst(2).joined()      // ক্ষ -> kh
                } else if parts.count > 1 && parts[0] == "j" && parts[1] == "n" {
                    cons = "gy" + parts.dropFirst(2).joined()      // জ্ঞ -> gy
                }
                var u = Unit(kind: .syllable, consonants: cons, isConjunct: parts.count > 1)
                if i < n, s[i] == virama {
                    u.vowel = ""                                    // explicit no-vowel
                    i += 1
                } else if i < n, let v = vowelSigns[s[i]] {
                    u.vowel = v
                    i += 1
                }
                units.append(u)
            } else if let v = independentVowels[c] {
                i += 1
                var vowel = v
                // অ্যা -> "a" (as in অ্যাপ "app")
                if c == shortA, i + 1 < n, s[i] == virama, s[i + 1] == ya {
                    i += 2
                    if i < n, s[i] == aaSign { i += 1 }
                    vowel = "a"
                } else if i < n, s[i] == virama {
                    i += 1                                          // অ্ন -> on
                }
                units.append(Unit(kind: .syllable, consonants: "", vowel: vowel))
            } else if let v = vowelSigns[c] {
                // A vowel sign with no consonant before it: ামা -> ama
                units.append(Unit(kind: .syllable, consonants: "", vowel: v)); i += 1
            } else if c == virama {
                units.append(Unit(kind: .literal, literal: "")); i += 1   // stray: drop
            } else if c == anusvara {
                units.append(Unit(kind: .literal, literal: "ng")); i += 1
            } else if c == visarga {
                units.append(Unit(kind: .literal, literal: "h")); i += 1
            } else if c == chandrabindu {
                units.append(Unit(kind: .literal, literal: "")); i += 1
            } else if c == khandaTa {
                units.append(Unit(kind: .literal, literal: "t")); i += 1
            } else if (0x09E6...0x09EF).contains(c.value) {
                units.append(Unit(kind: .literal, literal: String(Character(Unicode.Scalar(c.value - 0x09E6 + 0x30)!))))
                i += 1
            } else if (0x0980...0x09FF).contains(c.value) {
                units.append(Unit(kind: .literal, literal: "")); i += 1   // never leak Bangla
            } else {
                units.append(Unit(kind: .literal, literal: String(Character(c)))); i += 1
            }
        }
        return units
    }

    // MARK: Romanize

    /// Romanizes one Bangla word using the letter rules.
    ///
    /// The hard part is the inherent vowel "o" that Bangla doesn't write:
    /// - first syllable keeps it: কথা -> kotha
    /// - a middle syllable drops it when the next consonant has a written vowel: করছি -> korchi
    /// - the last syllable drops it, unless it is a conjunct: কেমন -> kemon, ব্যস্ত -> bysto
    public static func romanize(_ word: String) -> String {
        let us = units(normalize(word))
        var out = ""
        for (k, u) in us.enumerated() {
            if u.kind == .literal { out += u.literal; continue }
            if let v = u.vowel { out += u.consonants + v; continue }

            let next: Unit? = k + 1 < us.count ? us[k + 1] : nil
            let vowel: String
            if next == nil || next!.kind == .literal {
                // Word final, or right before ং/ঃ/ঁ/ৎ.
                if let nx = next, nx.literal == "ng" || nx.literal == "h" || nx.literal == "t" {
                    vowel = "o"                                  // রং -> rong
                } else if u.isConjunct || k == 0 {
                    vowel = "o"                                  // ব্যস্ত, single-letter words
                } else {
                    vowel = ""                                   // কেমন -> kemon
                }
            } else {
                let nextHasWrittenVowel = next!.vowel != nil && !next!.consonants.isEmpty
                vowel = (k > 0 && nextHasWrittenVowel) ? "" : "o"
            }
            out += u.consonants + vowel
        }
        return out
    }
}
