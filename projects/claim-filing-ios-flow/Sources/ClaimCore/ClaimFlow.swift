import Foundation

public enum Screen: String, Encodable, Sendable {
    case form, review, sent, waiting, rejected
}

public struct PendingClaim: Codable, Equatable, Sendable {
    public let key: String
    public let claim: NewClaim
}

public protocol Outbox: Sendable {
    func load() async -> PendingClaim?
    func save(_ pending: PendingClaim?) async
}

public actor MemoryOutbox: Outbox {
    private var pending: PendingClaim?
    public init() {}
    public func load() -> PendingClaim? { pending }
    public func save(_ pending: PendingClaim?) { self.pending = pending }
}

public struct Snapshot: Encodable, Equatable, Sendable {
    public var screen = Screen.form
    public var form = ClaimForm()
    public var errors: [String] = []
    public var notes: [String] = []
    public var draftedBy: String?
    public var message = ""
    public var claim: Claim?
    public init() {}
}

/// The view model behind the SwiftUI screens and the browser page.
public actor ClaimFlow {
    private let api: ClaimsAPI
    private let outbox: any Outbox
    private let newKey: @Sendable () -> String
    private var sending = false
    private var reviewed: PendingClaim?
    public private(set) var state = Snapshot()

    public init(api: ClaimsAPI, outbox: any Outbox,
                newKey: @escaping @Sendable () -> String = { UUID().uuidString.lowercased() }) {
        self.api = api
        self.outbox = outbox
        self.newKey = newKey
    }

    public func apply(_ draft: Draft) {
        guard state.screen == .form else { return }
        state.form = draft.form
        state.notes = draft.notes
        state.draftedBy = draft.source
        state.errors = []
    }

    public func review(_ form: ClaimForm) {
        guard state.screen == .form else { return }
        state.form = form
        do {
            reviewed = PendingClaim(key: newKey(), claim: try form.validated())
            state.errors = []
            state.screen = .review
        } catch {
            state.errors = (error as? FormError)?.messages ?? []
        }
    }

    public func edit() {
        guard state.screen == .review || state.screen == .rejected else { return }
        state.screen = .form
        state.message = ""
    }

    public func submit() async {
        guard state.screen == .review, !sending, let reviewed else { return }
        await outbox.save(reviewed)
        await flush()
    }

    /// Also run at launch and when the network comes back.
    public func flush() async {
        guard !sending else { return }
        sending = true
        defer { sending = false }
        guard let pending = await outbox.load() else { return }
        do {
            let claim = try await api.submit(pending.claim, key: pending.key)
            await outbox.save(nil)
            state.claim = claim
            state.message = ""
            state.screen = .sent
        } catch APIError.rejected(let reason) {
            await outbox.save(nil)
            state.message = "The claim was not accepted: \(reason)"
            state.screen = .rejected
        } catch {
            state.message = Self.explain(error)
            state.screen = .waiting
        }
    }

    public func startOver() async {
        guard state.screen == .sent else { return }
        reviewed = nil
        state = Snapshot()
    }

    static func explain(_ error: any Error) -> String {
        switch error as? APIError {
        case .offline:
            "No connection. Your claim is saved on this phone and has not left it."
        case .timedOut:
            "We sent your claim but heard nothing back. It is saved, and sending again will not file it twice."
        case .server(let code):
            "The claims service is failing (HTTP \(code)). Your claim is saved; try again."
        case .unreadable(let why):
            "The claims service answered in a way this app cannot read: \(why). Your claim is saved, and no claim number is shown until one can be read."
        case .unauthorized:
            "You were signed out. Your claim is saved; sign in and send it again."
        default:
            "Something went wrong. Your claim is saved; try again."
        }
    }
}
