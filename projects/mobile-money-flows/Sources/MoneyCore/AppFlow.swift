import Foundation

public enum Screen: String, Codable, Sendable {
    case welcome, verify, home, compose, review, sending, checking, unknown, sent, failed, signIn, card
}

public struct Snapshot: Codable, Equatable, Sendable {
    public var screen: Screen
    public var name: String
    public var balance: String
    public var points: Int
    public var payees: [String]
    public var draft: Draft
    public var reference: String?
    public var message: String?
    public var cardFrozen: Bool
    public var cardBusy: Bool
}

public enum Intent: Equatable, Sendable {
    case register(name: String, phone: String)
    case verify(code: String)
    case startTransfer
    case ask(String)
    case review(Draft)
    case edit
    case confirm
    case retry
    case checkAgain
    case signIn
    case openCard
    case setCardFrozen(Bool)
    case home
    case relaunch
}

/// Survives the app being killed. On iOS this is the Keychain.
public protocol PendingStore: Sendable {
    func load() -> TransferRequest?
    func save(_ request: TransferRequest?)
}

public final class MemoryPendingStore: PendingStore, @unchecked Sendable {
    private let lock = NSLock()
    private var value: TransferRequest?
    public init() {}
    public func load() -> TransferRequest? { lock.withLock { value } }
    public func save(_ request: TransferRequest?) { lock.withLock { value = request } }
}

/// Coordinator and view model for every screen. `start` changes the screen before it returns,
/// so a second tap already sees the new state; the returned task finishes the network work.
public actor AppFlow {
    public static let payees = ["Aina", "Ben", "Chloe"]
    public static let demoCode = "246810"

    private let bank: any BankAPI
    private let store: any PendingStore
    private let newKey: @Sendable () -> String
    private var state = Snapshot(screen: .welcome, name: "", balance: "", points: 0, payees: AppFlow.payees,
                                 draft: Draft(), reference: nil, message: nil, cardFrozen: false, cardBusy: false)
    private var request: TransferRequest?
    private var counted: Set<String> = []

    public init(bank: any BankAPI, store: any PendingStore = MemoryPendingStore(),
                newKey: @escaping @Sendable () -> String = { UUID().uuidString.lowercased() }) {
        self.bank = bank
        self.store = store
        self.newKey = newKey
    }

    public func snapshot() async -> Snapshot {
        let cents = await bank.balanceCents()
        var copy = state
        copy.balance = Money.format(cents)
        return copy
    }

    @discardableResult
    public func start(_ intent: Intent) -> Task<Void, Never>? {
        switch (intent, state.screen) {
        case let (.register(name, phone), .welcome):
            let trimmed = name.trimmingCharacters(in: .whitespaces)
            if trimmed.isEmpty || trimmed.count > 40 {
                state.message = "Enter the name on your ID."
            } else if phone.filter(\.isNumber).count < 10 {
                state.message = "Enter a 10-digit mobile number."
            } else {
                state.name = trimmed
                go(.verify)
            }
        case let (.verify(code), .verify):
            if code.filter(\.isNumber) == Self.demoCode { go(.home) } else { state.message = "That code does not match. Check the text message." }
        case (.startTransfer, .home), (.startTransfer, .sent):
            state.draft = Draft()
            request = nil
            go(.compose)
        case let (.ask(sentence), .home):
            let result = Assistant.draft(from: String(sentence.prefix(200)), payees: Self.payees)
            state.draft = result.draft
            request = nil
            go(.compose)
            state.message = result.missing.isEmpty
                ? "Filled in from your sentence. Nothing is sent until you confirm."
                : "I could not tell \(result.missing.joined(separator: " or ")). Please fill it in."
        case let (.review(draft), .compose):
            state.draft = draft
            guard Self.payees.contains(draft.payee) else { state.message = "Choose who to pay."; return nil }
            guard let cents = Money.cents(from: draft.amount), cents > 0 else {
                state.message = "Enter an amount such as 25 or 25.50."
                return nil
            }
            guard cents <= 500_000 else { state.message = "The most you can send at once is $5,000."; return nil }
            // One key per reviewed transfer: every retry reuses it, an edit mints a new one.
            request = TransferRequest(key: newKey(), payee: draft.payee, cents: cents, note: String(draft.note.prefix(80)))
            go(.review)
        case (.edit, .review), (.edit, .failed):
            request = nil
            store.save(nil)
            go(.compose)
        case (.confirm, .review), (.retry, .failed):
            guard let request else { return nil }
            store.save(request)
            go(.sending)
            return Task { await self.submit(request) }
        case (.checkAgain, .unknown):
            guard let request else { return nil }
            go(.checking)
            return Task { await self.resolve(request) }
        case (.signIn, .signIn):
            go(.sending)
            return Task { await self.signInThenReview() }
        case (.openCard, .home):
            go(.card)
        case let (.setCardFrozen(frozen), .card):
            guard !state.cardBusy, frozen != state.cardFrozen else { return nil }
            state.cardFrozen = frozen
            state.cardBusy = true
            state.message = nil
            return Task { await self.saveCard(frozen) }
        case (.home, .sent), (.home, .card), (.home, .compose), (.home, .review), (.home, .failed):
            request = nil
            store.save(nil)
            go(.home)
        case (.relaunch, _):
            return relaunch()
        default:
            break
        }
        return nil
    }

    private func relaunch() -> Task<Void, Never>? {
        // A freshly launched app starts on welcome, so a saved transfer is checked from any screen.
        if store.load() == nil, state.screen == .welcome || state.screen == .verify { return nil }
        state.cardBusy = false
        state.draft = Draft()
        request = store.load()
        guard let pending = request else {
            go(.home)
            return nil
        }
        state.draft = Draft(payee: pending.payee, amount: String(Money.format(pending.cents).dropFirst()), note: pending.note)
        go(.checking)
        return Task { await self.resolve(pending) }
    }

    private func submit(_ sending: TransferRequest) async {
        do {
            let receipt = try await bank.submit(sending)
            guard request == sending else { return }
            succeed(receipt)
        } catch {
            guard request == sending else { return }
            switch error as? BankError {
            case .offline:
                fail("You are offline. Nothing left your account.")
            case .sessionExpired:
                go(.signIn)
                state.message = "You were signed out. Your transfer is kept."
            case let .declined(reason):
                store.save(nil)
                fail(reason)
            default:
                go(.checking)
                await resolve(sending)
            }
        }
    }

    /// After a lost reply or a killed app the phone does not know what happened, so it asks before offering anything.
    private func resolve(_ pending: TransferRequest) async {
        do {
            let receipt = try await bank.receipt(forKey: pending.key)
            guard request == pending else { return }
            if let receipt { succeed(receipt) } else { fail("The bank has no record of this transfer. Trying again cannot charge you twice.") }
        } catch {
            guard request == pending else { return }
            go(.unknown)
            state.message = "We cannot reach the bank, so we do not know yet if this was sent. Do not send it again."
        }
    }

    private func signInThenReview() async {
        do {
            try await bank.signIn()
            go(.review)
            state.message = "Signed in. Check the details and confirm again."
        } catch {
            go(.signIn)
            state.message = "Could not sign in. Check your connection."
        }
    }

    private func saveCard(_ frozen: Bool) async {
        do {
            try await bank.setCardFrozen(frozen)
        } catch {
            state.cardFrozen = !frozen
            state.message = "Could not \(frozen ? "freeze" : "unfreeze") the card. It is still \(frozen ? "active" : "frozen")."
        }
        state.cardBusy = false
    }

    private func succeed(_ receipt: Receipt) {
        store.save(nil)
        if counted.insert(receipt.reference).inserted { state.points += receipt.request.cents / 100 }
        go(.sent)
        state.reference = receipt.reference
    }

    private func fail(_ reason: String) {
        go(.failed)
        state.message = reason
    }

    private func go(_ screen: Screen) {
        state.screen = screen
        state.message = nil
        state.reference = nil
    }
}
