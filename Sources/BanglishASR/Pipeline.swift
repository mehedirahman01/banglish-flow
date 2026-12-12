import Foundation
import BanglishCore

/// Stations 3 to 5 together: recognize -> romanize -> clean up.
/// Trigger, capture and insertion live in the Mac and iPhone apps.
public struct PipelineResult: Sendable {
    public let bangla: String          // what the model wrote
    public let romanized: String       // after the romanizer
    public let text: String            // after cleanup: what gets typed
    public let timings: [String: Double]  // seconds per station
}

public final class Pipeline: @unchecked Sendable {
    public let transcriber: Transcriber
    public var romanizer: Romanizer
    public var cleanup: Cleanup

    public init(transcriber: Transcriber, romanizer: Romanizer = .bundled(), cleanup: Cleanup = Cleanup()) {
        self.transcriber = transcriber
        self.romanizer = romanizer
        self.cleanup = cleanup
    }

    public func run(path: String) async throws -> PipelineResult {
        let t0 = Date()
        let bangla = try await transcriber.transcribe(path: path)
        return finish(bangla: bangla, asrSeconds: Date().timeIntervalSince(t0))
    }

    public func run(samples: [Float]) async throws -> PipelineResult {
        let t0 = Date()
        let bangla = try await transcriber.transcribe(samples: samples)
        return finish(bangla: bangla, asrSeconds: Date().timeIntervalSince(t0))
    }

    private func finish(bangla: String, asrSeconds: Double) -> PipelineResult {
        let t1 = Date()
        let romanized = romanizer.romanize(bangla)
        let t2 = Date()
        let text = cleanup.clean(romanized)
        let t3 = Date()
        return PipelineResult(
            bangla: bangla, romanized: romanized, text: text,
            timings: ["asr": asrSeconds,
                      "romanize": t2.timeIntervalSince(t1),
                      "cleanup": t3.timeIntervalSince(t2)])
    }
}
