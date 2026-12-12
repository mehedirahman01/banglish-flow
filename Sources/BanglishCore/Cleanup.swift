import Foundation

/// Station 5: rule-based cleanup of Banglish text. Runs in well under 5 ms.
public struct Cleanup: Sendable {
    public struct Options: Sendable {
        /// Words removed when they stand alone.
        public var fillers: Set<String> = ["um", "umm", "ummm", "uh", "uhh", "hmm", "hm", "er", "erm", "aa", "aaa", "eh"]
        /// Remove the filler "mane", except in "ki mane" / "er mane" where it means "meaning".
        public var removeMane = true
        public var capitalizeSentences = true
        public var addFinalPunctuation = true
        /// Spoken command -> inserted text.
        public var voiceCommands: [String: String] = ["notun line": "\n", "new line": "\n"]
        public init() {}
    }

    public var options: Options

    public init(options: Options = Options()) {
        self.options = options
    }

    public func clean(_ input: String) -> String {
        var text = input

        // Voice commands first, case-insensitive, swallowing spaces and a comma or full stop around them.
        for (phrase, replacement) in options.voiceCommands {
            let pattern = "[ ,.]*\\b" + NSRegularExpression.escapedPattern(for: phrase) + "\\b[ ,.]*"
            text = text.replacingOccurrences(
                of: pattern, with: replacement == "\n" ? "\n" : replacement,
                options: [.regularExpression, .caseInsensitive])
        }

        // Fillers: a filler word plus the comma or space after it.
        if !options.fillers.isEmpty {
            let alts = options.fillers.sorted { $0.count > $1.count }
                .map(NSRegularExpression.escapedPattern(for:)).joined(separator: "|")
            text = text.replacingOccurrences(
                of: "\\b(?:\(alts))\\b[,.]?\\s*", with: "",
                options: [.regularExpression, .caseInsensitive])
        }

        if options.removeMane {
            text = text.replacingOccurrences(
                of: "(?<!\\bki )(?<!\\ber )\\bmane\\b[,.]?\\s*", with: "",
                options: [.regularExpression, .caseInsensitive])
        }

        // Tidy spacing around punctuation, and repeated spaces (keep newlines).
        text = text.replacingOccurrences(of: "[ \\t]+([,.?!])", with: "$1", options: .regularExpression)
        text = text.replacingOccurrences(of: "([,.?!])(?=[^\\s,.?!\\d])", with: "$1 ", options: .regularExpression)
        text = text.replacingOccurrences(of: "[ \\t]{2,}", with: " ", options: .regularExpression)
        text = text.replacingOccurrences(of: "[ \\t]*\\n[ \\t]*", with: "\n", options: .regularExpression)
        text = text.replacingOccurrences(of: ",{2,}", with: ",", options: .regularExpression)
        text = text.trimmingCharacters(in: CharacterSet(charactersIn: " \t,"))

        if text.isEmpty { return text }

        if options.capitalizeSentences { text = Cleanup.capitalizeSentences(text) }

        if options.addFinalPunctuation, let last = text.last, !".?!\n".contains(last) {
            text += "."
        }
        return text
    }

    static func capitalizeSentences(_ s: String) -> String {
        var out = ""
        var capNext = true
        for ch in s {
            if capNext, ch.isLetter {
                out += ch.uppercased()
                capNext = false
            } else {
                out.append(ch)
            }
            if ch == "." || ch == "?" || ch == "!" || ch == "\n" { capNext = true }
        }
        return out
    }
}
