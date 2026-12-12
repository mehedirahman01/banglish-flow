import Foundation
import WhisperKit
import BanglishCore

// Benchmark runner. Never used by the app; see bench/README.md.
//
//   asr-bench transcribe <model-folder> <options.json> <wav>...   -> JSON lines on stdout
//   asr-bench romanize < lines.txt                                -> one romanized line per input line
//
// `transcribe` with default options copies Transcriber.decodingOptions and its
// split-and-redo step, but also reports tokens, limits and timings.

struct BenchOptions: Codable {
    var language: String? = "bn"        // null or "auto" = detect
    var timestamps: Bool? = false
    var prefillPrompt: Bool? = true
    var split: Bool? = true             // the app's split-and-redo at 224 tokens
    var suppressTokens: [Int]? = nil    // the app suppresses none; Hugging Face uses generation_config's list
    var suppressBlank: Bool? = false
    var compute: String? = nil          // nil = WhisperKit default, else cpu | gpu | ane | all
}

func emit(_ d: [String: Any]) {
    let data = try! JSONSerialization.data(withJSONObject: d, options: [.sortedKeys, .withoutEscapingSlashes])
    FileHandle.standardOutput.write(data + Data("\n".utf8))
}

func usage() -> Never {
    FileHandle.standardError.write(Data("usage: asr-bench transcribe <model> <options.json> <wav>... | asr-bench romanize\n".utf8))
    exit(2)
}

let args = Array(CommandLine.arguments.dropFirst())
guard let mode = args.first else { usage() }

if mode == "romanize" {
    // Same two steps as Pipeline.finish().
    let romanizer = Romanizer.bundled()
    let cleanup = Cleanup()
    while let line = readLine(strippingNewline: true) {
        let out = cleanup.clean(romanizer.romanize(line))
        print(out.replacingOccurrences(of: "\n", with: " "))
    }
    exit(0)
}

guard mode == "transcribe", args.count >= 4 else { usage() }
let opts = try JSONDecoder().decode(BenchOptions.self, from: Data(contentsOf: URL(fileURLWithPath: args[2])))
let auto = opts.language == nil || opts.language == "auto"

var compute: ModelComputeOptions?
switch opts.compute {
case "cpu": compute = ModelComputeOptions(audioEncoderCompute: .cpuOnly, textDecoderCompute: .cpuOnly)
case "gpu": compute = ModelComputeOptions(audioEncoderCompute: .cpuAndGPU, textDecoderCompute: .cpuAndGPU)
case "ane": compute = ModelComputeOptions(audioEncoderCompute: .cpuAndNeuralEngine, textDecoderCompute: .cpuAndNeuralEngine)
case "all": compute = ModelComputeOptions(audioEncoderCompute: .all, textDecoderCompute: .all)
default: compute = nil
}

let t0 = Date()
let pipe = try await WhisperKit(WhisperKitConfig(
    modelFolder: args[1], computeOptions: compute, verbose: false, prewarm: true, load: true, download: false))
emit(["event": "loaded", "load_s": Date().timeIntervalSince(t0)])

let decoding = DecodingOptions(
    task: .transcribe,
    language: auto ? nil : opts.language,
    temperature: 0,
    temperatureFallbackCount: 0,
    usePrefillPrompt: opts.prefillPrompt ?? true,
    detectLanguage: auto,
    skipSpecialTokens: true,
    withoutTimestamps: !(opts.timestamps ?? false),
    suppressBlank: opts.suppressBlank ?? false,
    supressTokens: opts.suppressTokens,
    compressionRatioThreshold: nil,
    firstTokenLogProbThreshold: nil,
    chunkingStrategy: .vad
)

struct Piece { var text: String; var tokens: [[Int]]; var hitLimit: Bool; var language: String; var calls: Int }

func run(_ samples: [Float]) async throws -> Piece {
    let results = try await pipe.transcribe(audioArray: samples, decodeOptions: decoding)
    let text = results.map(\.text).joined(separator: " ").trimmingCharacters(in: .whitespacesAndNewlines)
    let segs = results.flatMap(\.segments)
    var p = Piece(text: text, tokens: segs.map(\.tokens),
                  hitLimit: segs.contains { $0.tokens.count >= Constants.maxTokenContext - 1 },
                  language: results.first?.language ?? "", calls: 1)
    guard opts.split ?? true, p.hitLimit, samples.count > 4 * WhisperKit.sampleRate else { return p }
    let parts = try await VADAudioChunker(windowPadding: 0)
        .chunkAll(audioArray: samples, maxChunkLength: samples.count * 2 / 3, decodeOptions: nil)
    guard parts.count > 1 else { return p }
    var texts: [String] = []
    for part in parts {
        let sub = try await run(part.audioSamples)
        texts.append(sub.text)
        p.calls += sub.calls
        p.tokens += sub.tokens
    }
    p.text = texts.joined(separator: " ")
    return p
}

// The first file is transcribed once and thrown away, so clip 1 is not slower than the rest.
for (n, path) in ([args[3]] + args.dropFirst(3)).enumerated() {
    let id = URL(fileURLWithPath: path).deletingPathExtension().lastPathComponent
    do {
        let samples = try AudioProcessor.loadAudioAsFloatArray(fromPath: path)
        let t = Date()
        let r = try await run(samples)
        let wall = Date().timeIntervalSince(t)
        if n == 0 { emit(["event": "warmup", "wall_s": wall]); continue }
        emit(["event": "clip", "id": id, "raw": r.text, "wall_s": wall,
              "audio_s": Double(samples.count) / Double(WhisperKit.sampleRate),
              "language": r.language, "token_limit_hit": r.hitLimit, "decode_calls": r.calls, "tokens": r.tokens])
    } catch {
        if n == 0 { continue }
        emit(["event": "clip", "id": id, "raw": "", "error": "\(error)"])
    }
}
