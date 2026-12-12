import Foundation

/// A Bangla-script -> Banglish lookup table, loaded from a TSV file.
///
/// File format: one entry per line, `bangla<TAB>banglish`. Lines starting with
/// `#` and blank lines are ignored. The first entry for a word wins.
public struct Lexicon: Sendable {
    public private(set) var entries: [String: String] = [:]

    public init(entries: [String: String] = [:]) {
        self.entries = entries
    }

    public init(tsv: String) {
        for raw in tsv.split(whereSeparator: \.isNewline) {
            let line = raw.trimmingCharacters(in: .whitespaces)
            if line.isEmpty || line.hasPrefix("#") { continue }
            let cols = line.split(separator: "\t", maxSplits: 1).map {
                $0.trimmingCharacters(in: .whitespaces)
            }
            guard cols.count == 2, !cols[0].isEmpty, !cols[1].isEmpty else { continue }
            let key = Lexicon.key(cols[0])
            if entries[key] == nil { entries[key] = cols[1] }
        }
    }

    /// Loads a TSV that ships inside BanglishCore (e.g. "common_words").
    public static func bundled(_ name: String) -> Lexicon {
        guard let url = Bundle.module.url(forResource: name, withExtension: "tsv"),
              let text = try? String(contentsOf: url, encoding: .utf8) else {
            return Lexicon()
        }
        return Lexicon(tsv: text)
    }

    public func lookup(_ bangla: String) -> String? {
        entries[Lexicon.key(bangla)]
    }

    public mutating func set(_ bangla: String, _ banglish: String) {
        entries[Lexicon.key(bangla)] = banglish
    }

    public var count: Int { entries.count }

    /// Lookup key: Unicode-normalized (so ড় typed two ways matches).
    static func key(_ s: String) -> String {
        s.precomposedStringWithCanonicalMapping
    }

    public func tsv() -> String {
        entries.sorted { $0.key < $1.key }.map { "\($0.key)\t\($0.value)" }.joined(separator: "\n") + "\n"
    }
}

/// Layer 4: the user's own corrections, saved to a TSV file on disk.
public final class UserDictionary: @unchecked Sendable {
    public let fileURL: URL
    private var lexicon: Lexicon
    private let lock = NSLock()

    public init(fileURL: URL) {
        self.fileURL = fileURL
        let text = (try? String(contentsOf: fileURL, encoding: .utf8)) ?? ""
        self.lexicon = Lexicon(tsv: text)
    }

    public func lookup(_ bangla: String) -> String? {
        lock.lock(); defer { lock.unlock() }
        return lexicon.lookup(bangla)
    }

    /// Saves a correction: this Bangla word should always come out as `banglish`.
    public func add(bangla: String, banglish: String) throws {
        lock.lock(); defer { lock.unlock() }
        lexicon.set(bangla, banglish)
        try FileManager.default.createDirectory(
            at: fileURL.deletingLastPathComponent(), withIntermediateDirectories: true)
        try lexicon.tsv().write(to: fileURL, atomically: true, encoding: .utf8)
    }

    public var count: Int { lock.lock(); defer { lock.unlock() }; return lexicon.count }
}
