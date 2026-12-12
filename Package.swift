// swift-tools-version: 5.10
import PackageDescription

let package = Package(
    name: "Banglish",
    platforms: [.macOS(.v14), .iOS(.v17)],
    products: [
        .library(name: "BanglishCore", targets: ["BanglishCore"]),
        .library(name: "BanglishASR", targets: ["BanglishASR"]),
        .executable(name: "banglish-cli", targets: ["banglish-cli"]),
    ],
    dependencies: [
        // WhisperKit now lives in the argmax-oss-swift repo.
        .package(url: "https://github.com/argmaxinc/argmax-oss-swift.git", from: "0.9.0"),
    ],
    targets: [
        // Pure Swift: romanizer + cleanup. No model, so its tests run fast anywhere.
        .target(
            name: "BanglishCore",
            resources: [.process("Resources")]
        ),
        // Speech recognition (WhisperKit) + the full pipeline.
        .target(
            name: "BanglishASR",
            dependencies: [
                "BanglishCore",
                .product(name: "WhisperKit", package: "argmax-oss-swift"),
            ]
        ),
        // Command-line harness: transcribe audio files and print Bangla + Banglish.
        .executableTarget(
            name: "banglish-cli",
            dependencies: ["BanglishASR", "BanglishCore"]
        ),
        // Benchmark runner for bench/ (raw text, tokens, timings). Not used by the app.
        .executableTarget(
            name: "asr-bench",
            dependencies: [
                "BanglishCore",
                .product(name: "WhisperKit", package: "argmax-oss-swift"),
            ]
        ),
        .testTarget(
            name: "BanglishCoreTests",
            dependencies: ["BanglishCore"]
        ),
    ]
)
