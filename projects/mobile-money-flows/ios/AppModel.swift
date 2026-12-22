import LocalAuthentication
import MoneyCore
import Security
import SwiftUI

@MainActor
final class AppModel: ObservableObject {
    @Published private(set) var app: Snapshot?
    // Swap `SimulatedBank` for a URLSession client that conforms to `BankAPI`.
    private let flow = AppFlow(bank: SimulatedBank(), store: KeychainPendingStore())

    func send(_ intent: Intent) {
        Task {
            if intent == .signIn, await !unlock() { return }
            let work = await flow.start(intent)
            app = await flow.snapshot()
            await work?.value
            app = await flow.snapshot()
        }
    }

    func load() async { app = await flow.snapshot() }

    private func unlock() async -> Bool {
        (try? await LAContext().evaluatePolicy(.deviceOwnerAuthentication, localizedReason: "Sign in to finish your transfer")) ?? false
    }
}

/// Holds the one transfer that may be in flight, so a killed app can ask the bank about it.
struct KeychainPendingStore: PendingStore {
    private var query: [String: Any] {
        [kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "pending-transfer"]
    }

    func load() -> TransferRequest? {
        var search = query
        search[kSecReturnData as String] = true
        var item: CFTypeRef?
        guard SecItemCopyMatching(search as CFDictionary, &item) == errSecSuccess, let data = item as? Data else { return nil }
        return try? JSONDecoder().decode(TransferRequest.self, from: data)
    }

    func save(_ request: TransferRequest?) {
        SecItemDelete(query as CFDictionary)
        guard let request, let data = try? JSONEncoder().encode(request) else { return }
        var item = query
        item[kSecValueData as String] = data
        item[kSecAttrAccessible as String] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        SecItemAdd(item as CFDictionary, nil)
    }
}
