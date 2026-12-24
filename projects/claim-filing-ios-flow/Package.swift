// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "ClaimFilingFlow",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [.library(name: "ClaimCore", targets: ["ClaimCore"])],
    targets: [
        .target(name: "ClaimCore"),
        .executableTarget(name: "ClaimServer", dependencies: ["ClaimCore"]),
        .testTarget(name: "ClaimCoreTests", dependencies: ["ClaimCore"]),
    ]
)
