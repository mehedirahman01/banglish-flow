import Foundation

/// Turns Bangla-script text (what the speech model writes) into Banglish.
///
/// Each Bangla word is looked up in order, and the first hit wins:
/// 1. the user's own corrections
/// 2. the English-word table (মিটিং -> meeting)
/// 3. the common-word table (আছে -> ache)
/// 4. the letter rules (BengaliRules)
/// Latin-script words (the model sometimes writes English directly) pass through.
public struct Romanizer: Sendable {
    public enum Source: String, Sendable { case user, english, common, rules, passthrough }

    public struct Token: Sendable, Equatable {
        public let original: String
        public let output: String
        public let source: Source
    }

    public var english: Lexicon
    public var common: Lexicon
    public var user: UserDictionary?

    public init(english: Lexicon, common: Lexicon, user: UserDictionary? = nil) {
        self.english = english
        self.common = common
        self.user = user
    }

    /// Uses the tables bundled with BanglishCore.
    public static func bundled(user: UserDictionary? = nil) -> Romanizer {
        Romanizer(english: .bundled("english_words"), common: .bundled("common_words"), user: user)
    }

    public func romanize(_ text: String) -> String {
        tokens(text).map(\.output).joined()
    }

    /// Word-by-word result, with where each word came from. Useful for the eval
    /// report ("which words did the rules guess?").
    public func tokens(_ text: String) -> [Token] {
        Romanizer.split(text).map { piece in
            guard BengaliRules.containsBangla(piece) else {
                return Token(original: piece, output: Romanizer.mapPunctuation(piece), source: .passthrough)
            }
            if let u = user?.lookup(piece) { return Token(original: piece, output: u, source: .user) }
            if let e = english.lookup(piece) { return Token(original: piece, output: e, source: .english) }
            if let c = common.lookup(piece) { return Token(original: piece, output: c, source: .common) }
            return Token(original: piece, output: BengaliRules.romanize(piece), source: .rules)
        }
    }

    /// Splits into alternating word / non-word pieces, so spacing and
    /// punctuation survive exactly. A word is a run of Bangla letters/marks or
    /// Latin letters/digits.
    static func split(_ text: String) -> [String] {
        var pieces: [String] = []
        var current = ""
        var currentIsWord: Bool? = nil
        for ch in text {
            let isWord = Romanizer.isWordChar(ch)
            if currentIsWord == nil || currentIsWord == isWord {
                current.append(ch)
            } else {
                pieces.append(current)
                current = String(ch)
            }
            currentIsWord = isWord
        }
        if !current.isEmpty { pieces.append(current) }
        return pieces
    }

    static func isWordChar(_ ch: Character) -> Bool {
        if ch == "\u{0964}" || ch == "\u{0965}" { return false }          // । ॥
        for sc in ch.unicodeScalars {
            if (0x0980...0x09FF).contains(sc.value) { return true }
            if sc.value == 0x200C || sc.value == 0x200D { return true }     // ZWNJ / ZWJ
        }
        return ch.isLetter || ch.isNumber || ch == "'"
    }

    /// Bangla full stop to ".", Bangla digits to ASCII.
    static func mapPunctuation(_ s: String) -> String {
        BengaliRules.asciiDigits(
            s.replacingOccurrences(of: "\u{0964}", with: ".")
             .replacingOccurrences(of: "\u{0965}", with: "."))
    }
}
