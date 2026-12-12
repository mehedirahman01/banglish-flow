import XCTest
@testable import BanglishCore

final class RomanizerTests: XCTestCase {
    let romanizer = Romanizer(
        english: Lexicon(tsv: "মিটিং\tmeeting\nডেডলাইন\tdeadline\n"),
        common: Lexicon(tsv: "আমি\tami\nভালো\tbhalo\nআছি\tachi\nকাল\tkal\n"))

    func testSentence() {
        XCTAssertEqual(romanizer.romanize("আমি ভালো আছি।"), "ami bhalo achi.")
    }

    func testEnglishTableWins() {
        XCTAssertEqual(romanizer.romanize("কাল মিটিং"), "kal meeting")
    }

    func testLatinPassesThrough() {
        XCTAssertEqual(romanizer.romanize("আমি Zoom এ আছি"), "ami Zoom e achi")
    }

    func testRulesFallback() {
        let t = romanizer.tokens("করছি")
        XCTAssertEqual(t.first?.output, "korchi")
        XCTAssertEqual(t.first?.source, .rules)
    }

    func testUserDictionaryWinsAndPersists() throws {
        let url = FileManager.default.temporaryDirectory
            .appendingPathComponent(UUID().uuidString).appendingPathComponent("user.tsv")
        let dict = UserDictionary(fileURL: url)
        try dict.add(bangla: "খেয়েছি", banglish: "khaisi")
        var r = romanizer
        r.user = UserDictionary(fileURL: url)        // reload from disk
        XCTAssertEqual(r.romanize("খেয়েছি"), "khaisi")
    }

    func testBundledTablesLoad() {
        let r = Romanizer.bundled()
        XCTAssertGreaterThan(r.common.count, 100)
        XCTAssertGreaterThan(r.english.count, 100)
        XCTAssertEqual(r.romanize("আমার মিটিং আছে"), "amar meeting ache")
    }
}
