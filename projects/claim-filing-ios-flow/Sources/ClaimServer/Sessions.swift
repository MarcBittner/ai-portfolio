import ClaimCore
import Foundation

struct Command: Decodable, Sendable {
    var session: String?
    var action: String
    var text: String?
    var form: ClaimForm?
    var mode: BackendMode?
}

struct Reply: Encodable {
    let session: String
    let app: Snapshot
    let mode: BackendMode
    let claims: [StoredClaim]
    let calls: [CallLog]
}

actor Sessions {
    private struct Entry {
        let backend: DemoBackend
        let api: ClaimsAPI
        let flow: ClaimFlow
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
            let backend = DemoBackend()
            let api = ClaimsAPI(transport: backend)
            entries[id] = Entry(backend: backend, api: api, flow: ClaimFlow(api: api, outbox: MemoryOutbox()), used: clock)
        }
        entries[id]!.used = clock
        let entry = entries[id]!
        switch command.action {
        case "draft", "askModel":
            let text = String((command.text ?? "").prefix(400))
            if !text.trimmingCharacters(in: .whitespaces).isEmpty {
                await entry.flow.apply(await Drafter.draft(text, model: command.action == "askModel" ? Gateway.model : nil))
            }
        case "review": if let form = command.form { await entry.flow.review(form) }
        case "edit": await entry.flow.edit()
        case "submit": await entry.flow.submit()
        case "send": await entry.flow.flush()
        case "new": await entry.flow.startOver()
        case "mode": if let mode = command.mode { await entry.backend.set(mode) }
        default: break
        }
        return Reply(session: id, app: await entry.flow.state, mode: await entry.backend.current(),
                     claims: await entry.backend.claims, calls: await entry.api.calls)
    }
}
