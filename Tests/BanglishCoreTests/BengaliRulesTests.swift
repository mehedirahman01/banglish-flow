import XCTest
@testable import BanglishCore

final class BengaliRulesTests: XCTestCase {
    // Words chosen to exercise each rule. Values match the Python prototype.
    func testInherentVowel() {
        XCTAssertEqual(BengaliRules.romanize("কথা"), "kotha")     // first syllable keeps "o"
        XCTAssertEqual(BengaliRules.romanize("করছি"), "korchi")   // middle "o" dropped
        XCTAssertEqual(BengaliRules.romanize("আমরা"), "amra")
        XCTAssertEqual(BengaliRules.romanize("বলতে"), "bolte")
        XCTAssertEqual(BengaliRules.romanize("কেমন"), "kemon")    // final "o" dropped
        XCTAssertEqual(BengaliRules.romanize("কমল"), "komol")
        XCTAssertEqual(BengaliRules.romanize("নতুন"), "notun")
    }

    func testVowelsAndSigns() {
        XCTAssertEqual(BengaliRules.romanize("আমি"), "ami")
        XCTAssertEqual(BengaliRules.romanize("ভালো"), "bhalo")
        XCTAssertEqual(BengaliRules.romanize("আছে"), "ache")
        XCTAssertEqual(BengaliRules.romanize("দেখা"), "dekha")
    }

    func testConjuncts() {
        XCTAssertEqual(BengaliRules.romanize("কিন্তু"), "kintu")
        XCTAssertEqual(BengaliRules.romanize("ক্ষমা"), "khoma")
        XCTAssertEqual(BengaliRules.romanize("জ্ঞান"), "gyan")
        XCTAssertEqual(BengaliRules.romanize("ব্যস্ত"), "byosto")
        XCTAssertEqual(BengaliRules.romanize("স্বামী"), "sami")
    }

    func testSpecialMarks() {
        XCTAssertEqual(BengaliRules.romanize("বাংলা"), "bangla")
        XCTAssertEqual(BengaliRules.romanize("রং"), "rong")
        XCTAssertEqual(BengaliRules.romanize("চাঁদ"), "chad")
        XCTAssertEqual(BengaliRules.romanize("অ্যাপ"), "ap")
        XCTAssertEqual(BengaliRules.romanize("উৎসব"), "utsob")
    }

    func testNuktaBothForms() {
        // য় as one code point and as য + nukta must give the same result.
        XCTAssertEqual(BengaliRules.romanize("সম\u{09DF}"), "somoy")
        XCTAssertEqual(BengaliRules.romanize("সম\u{09AF}\u{09BC}"), "somoy")
        XCTAssertEqual(BengaliRules.romanize("প\u{09A1}\u{09BC}া"), "pora")
    }

    func testDigits() {
        XCTAssertEqual(BengaliRules.asciiDigits("১২৩"), "123")
    }

    func testSplitVowelSignsAreJoined() {
        let split = "\u{0987}\u{09AF}\u{09BC}\u{09C7}\u{09BE}\u{09B0}"
        let joined = "\u{0987}\u{09AF}\u{09BC}\u{09CB}\u{09B0}"
        XCTAssertEqual(BengaliRules.romanize(split), "iyor")
        XCTAssertEqual(BengaliRules.romanize(split), BengaliRules.romanize(joined))
        // ে + ৗ is the same as ৌ
        XCTAssertEqual(BengaliRules.romanize("\u{09AC}\u{09C7}\u{09D7}"), BengaliRules.romanize("\u{09AC}\u{09CC}"))
    }

    func testViramaAfterIndependentVowel() {
        XCTAssertEqual(BengaliRules.romanize("\u{0985}\u{09CD}\u{09A8}"), "on")
    }

    func testStrayVowelSign() {
        XCTAssertEqual(BengaliRules.romanize("\u{09BE}\u{09AE}\u{09BE}"), "ama")
    }

    func testNoBanglaLeaks() {
        let inputs = [
            "\u{0985}\u{09CD}\u{09A8}",
            "\u{0987}\u{09AF}\u{09BC}\u{09C7}\u{09BE}\u{09B0}",
            "\u{099B}\u{09BF}\u{09B2}\u{0964}\u{09BE}\u{09AE}\u{09BE}",
            "\u{0079}\u{09BE}",
        ]
        for s in inputs {
            let out = BengaliRules.romanize(s)
            XCTAssertFalse(BengaliRules.containsBangla(out), "\(s) -> \(out)")
        }
    }
}
