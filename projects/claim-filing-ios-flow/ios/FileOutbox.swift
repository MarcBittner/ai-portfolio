import ClaimCore
import Foundation

/// Written to disk before the first attempt, so a killed app still knows what it was sending.
actor FileOutbox: Outbox {
    private let url = URL.applicationSupportDirectory.appending(path: "pending-claim.json")

    func load() -> PendingClaim? {
        (try? Data(contentsOf: url)).flatMap { try? JSONDecoder().decode(PendingClaim.self, from: $0) }
    }

    func save(_ pending: PendingClaim?) {
        guard let pending, let data = try? JSONEncoder().encode(pending) else {
            try? FileManager.default.removeItem(at: url)
            return
        }
        try? FileManager.default.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
        #if os(iOS)
        try? data.write(to: url, options: [.atomic, .completeFileProtectionUnlessOpen])
        #else
        try? data.write(to: url, options: .atomic)
        #endif
    }
}
