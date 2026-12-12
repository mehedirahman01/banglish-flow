import Foundation
import WhisperKit

/// Station 3: speech -> Bangla-script text, using a Whisper model run by WhisperKit.
///
/// Keep one instance alive ("warm") so there is no load delay per dictation.
public actor Transcriber {
    private let pipe: WhisperKit
    public let modelFolder: String

    /// - Parameter modelFolder: the folder made by scripts/convert_model.sh,
    ///   e.g. ~/BanglishModels/mozilla-ai_whisper-large-v3-turbo-bn
    public init(modelFolder: String) async throws {
        self.modelFolder = modelFolder
        let config = WhisperKitConfig(
            modelFolder: modelFolder,
            verbose: false,
            prewarm: true,
            load: true,
            download: false
        )
        self.pipe = try await WhisperKit(config)
    }

    static var decodingOptions: DecodingOptions {
        DecodingOptions(
            task: .transcribe,
            language: "bn",
            temperature: 0,
            temperatureFallbackCount: 0, // a retry on normal Bangla comes back empty or garbled
            usePrefillPrompt: true,      // forces the language token instead of auto-detect
            skipSpecialTokens: true,
            withoutTimestamps: true,
            compressionRatioThreshold: nil,   // Bangla always scores above the default 2.4
            firstTokenLogProbThreshold: nil,  // with no retries this could only blank a clip
            chunkingStrategy: .vad            // only affects audio longer than 30 s
        )
    }

    /// Transcribes an audio file (wav, m4a, mp3, flac).
    public func transcribe(path: String) async throws -> String {
        try await transcribe(samples: AudioProcessor.loadAudioAsFloatArray(fromPath: path))
    }

    /// Transcribes 16 kHz mono float samples, as the mic capture produces them.
    public func transcribe(samples: [Float]) async throws -> String {
        let results = try await pipe.transcribe(audioArray: samples, decodeOptions: Self.decodingOptions)
        let text = results.map(\.text).joined(separator: " ").trimmingCharacters(in: .whitespacesAndNewlines)

        // Whisper stops after 224 tokens, which fast Bangla can reach in about 6 s,
        // and drops the rest. When that happens, split at a pause and redo each part.
        let hitLimit = results.flatMap(\.segments).contains { $0.tokens.count >= Constants.maxTokenContext - 1 }
        guard hitLimit, samples.count > 4 * WhisperKit.sampleRate else { return text }
        let parts = try await VADAudioChunker(windowPadding: 0)
            .chunkAll(audioArray: samples, maxChunkLength: samples.count * 2 / 3, decodeOptions: nil)
        guard parts.count > 1 else { return text }
        var texts: [String] = []
        for part in parts {
            texts.append(try await transcribe(samples: part.audioSamples))
        }
        return texts.joined(separator: " ")
    }
}
