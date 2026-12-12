import XCTest
@testable import BanglishCore

final class CleanupTests: XCTestCase {
    let cleanup = Cleanup()

    func testFillersRemoved() {
        XCTAssertEqual(cleanup.clean("umm ami bhalo achi"), "Ami bhalo achi.")
        XCTAssertEqual(cleanup.clean("ami, uh, kal ashbo"), "Ami, kal ashbo.")
    }

    func testManeFillerRemovedButMeaningKept() {
        XCTAssertEqual(cleanup.clean("mane ami kal ashbo"), "Ami kal ashbo.")
        XCTAssertEqual(cleanup.clean("eta ki mane?"), "Eta ki mane?")
    }

    func testNewLineCommand() {
        XCTAssertEqual(cleanup.clean("hello notun line kemon acho"), "Hello\nKemon acho.")
    }

    func testSpacingAndCapitals() {
        XCTAssertEqual(cleanup.clean("ami ashchi .tumi kothay ?"), "Ami ashchi. Tumi kothay?")
    }

    func testEmpty() {
        XCTAssertEqual(cleanup.clean("umm"), "")
    }
}
