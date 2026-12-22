// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "MobileMoneyFlows",
    platforms: [.iOS(.v17), .macOS(.v14)],
    products: [.library(name: "MoneyCore", targets: ["MoneyCore"])],
    targets: [
        .target(name: "MoneyCore"),
        .executableTarget(name: "MoneyServer", dependencies: ["MoneyCore"]),
        .testTarget(name: "MoneyCoreTests", dependencies: ["MoneyCore"]),
    ]
)
