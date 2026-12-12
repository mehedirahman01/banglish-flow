import Foundation
import BanglishASR
import BanglishCore

// Command-line harness: transcribes audio files and prints Bengali and Banglish text.
//
//   swift run -c release banglish-cli <model-folder> <audio files or a folder>...
//
// Prints one tab-separated line per file:
//   file  seconds  bangla  banglish
// Pipe it into a file and give it to scripts/eval_wer.py.

let args = Array(CommandLine.arguments.dropFirst())
guard args.count >= 2 else {
    FileHandle.standardError.write("usage: banglish-cli <model-folder> <audio files or folders>...\n".data(using: .utf8)!)
    exit(2)
}

let audioExts: Set<String> = ["wav", "m4a", "mp3", "flac", "aiff", "caf"]
var files: [URL] = []
for a in args.dropFirst() {
    let url = URL(fileURLWithPath: (a as NSString).expandingTildeInPath)
    var isDir: ObjCBool = false
    if FileManager.default.fileExists(atPath: url.path, isDirectory: &isDir), isDir.boolValue {
        let items = (try? FileManager.default.contentsOfDirectory(at: url, includingPropertiesForKeys: nil)) ?? []
        files += items.filter { audioExts.contains($0.pathExtension.lowercased()) }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
    } else {
        files.append(url)
    }
}

let modelFolder = (args[0] as NSString).expandingTildeInPath
let loadStart = Date()
let transcriber = try await Transcriber(modelFolder: modelFolder)
FileHandle.standardError.write("model loaded in \(String(format: "%.1f", Date().timeIntervalSince(loadStart)))s\n".data(using: .utf8)!)

let pipeline = Pipeline(transcriber: transcriber)
print("file\tseconds\tbangla\tbanglish")
for f in files {
    let r = try await pipeline.run(path: f.path)
    let total = r.timings.values.reduce(0, +)
    let clean = { (s: String) in s.replacingOccurrences(of: "\t", with: " ").replacingOccurrences(of: "\n", with: " ") }
    print("\(f.deletingPathExtension().lastPathComponent)\t\(String(format: "%.3f", total))\t\(clean(r.bangla))\t\(clean(r.text))")
}
