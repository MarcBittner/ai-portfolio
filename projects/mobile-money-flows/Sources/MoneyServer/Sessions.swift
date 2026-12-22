import Foundation
import MoneyCore

struct Command: Decodable {
    var session: String?
    var action: String
    var name: String?
    var phone: String?
    var code: String?
    var text: String?
    var payee: String?
    var amount: String?
    var note: String?
    var frozen: Bool?
    var network: NetworkCondition?

    var intent: Intent? {
        switch action {
        case "register": .register(name: name ?? "", phone: phone ?? "")
        case "verify": .verify(code: code ?? "")
        case "startTransfer": .startTransfer
        case "ask": .ask(text ?? "")
        case "review": .review(Draft(payee: payee ?? "", amount: amount ?? "", note: note ?? ""))
        case "edit": .edit
        case "confirm": .confirm
        case "retry": .retry
        case "checkAgain": .checkAgain
        case "signIn": .signIn
        case "openCard": .openCard
        case "setCardFrozen": .setCardFrozen(frozen ?? false)
        case "home": .home
        case "relaunch": .relaunch
        default: nil
        }
    }
}

struct Reply: Encodable {
    let session: String
    let app: Snapshot
    let network: NetworkCondition
    let debits: [Receipt]
    let requests: [String]
}

actor Sessions {
    private struct Entry {
        let bank: SimulatedBank
        let flow: AppFlow
        var used: Int
    }

    private var entries: [String: Entry] = [:]
    private var clock = 0
    private let limit = 300

    func handle(_ command: Command) async -> Reply {
        clock += 1
        let id = command.session.flatMap { entries[$0] == nil ? nil : $0 } ?? UUID().uuidString.lowercased()
        if entries[id] == nil {
            if entries.count >= limit, let oldest = entries.min(by: { $0.value.used < $1.value.used })?.key {
                entries[oldest] = nil
            }
            let bank = SimulatedBank { condition in
                try? await Task.sleep(for: .milliseconds(condition == .slow ? 3000 : 350))
            }
            entries[id] = Entry(bank: bank, flow: AppFlow(bank: bank), used: clock)
        }
        entries[id]?.used = clock
        let entry = entries[id]!
        if let network = command.network { await entry.bank.setCondition(network) }
        if let intent = command.intent { await entry.flow.start(intent) }
        return await Reply(session: id, app: entry.flow.snapshot(), network: entry.bank.currentCondition(),
                           debits: entry.bank.ledger, requests: entry.bank.requests)
    }
}
