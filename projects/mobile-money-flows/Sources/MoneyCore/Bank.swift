import Foundation

public enum BankError: Error, Equatable {
    case offline
    case timedOut
    case sessionExpired
    case declined(String)
}

public protocol BankAPI: Sendable {
    func submit(_ request: TransferRequest) async throws -> Receipt
    func receipt(forKey key: String) async throws -> Receipt?
    func setCardFrozen(_ frozen: Bool) async throws
    func signIn() async throws
    func balanceCents() async -> Int
}

/// An in-memory bank that fails on request, standing in for the backend.
public actor SimulatedBank: BankAPI {
    public private(set) var balance = 248_300
    public private(set) var ledger: [Receipt] = []
    public private(set) var requests: [String] = []
    public private(set) var cardFrozen = false
    private var condition = NetworkCondition.good
    private let delay: @Sendable (NetworkCondition) async -> Void

    public init(delay: @escaping @Sendable (NetworkCondition) async -> Void = { _ in }) {
        self.delay = delay
    }

    /// `replyLost` and `sessionExpired` hit one call and then clear, as a real blip would.
    public func setCondition(_ c: NetworkCondition) { condition = c }
    public func currentCondition() -> NetworkCondition { condition }
    public func balanceCents() -> Int { balance }

    private func reach(_ call: String) async throws {
        await delay(condition)
        if condition == .offline {
            log("\(call): no connection")
            throw BankError.offline
        }
        if condition == .sessionExpired {
            condition = .good
            log("\(call): 401 session expired")
            throw BankError.sessionExpired
        }
    }

    public func submit(_ request: TransferRequest) async throws -> Receipt {
        let call = "POST /transfers key \(request.key.prefix(8))"
        try await reach(call)
        let receipt: Receipt
        if let earlier = ledger.first(where: { $0.request.key == request.key }) {
            receipt = earlier
            log("\(call): 200 same key, returned the first receipt, no new debit")
        } else {
            guard request.cents <= balance else {
                log("\(call): 422 not enough money")
                throw BankError.declined("Not enough money in this account.")
            }
            balance -= request.cents
            receipt = Receipt(reference: "TX-\(1041 + ledger.count)", request: request)
            ledger.append(receipt)
            log("\(call): 201 debited \(Money.format(request.cents))")
        }
        if condition == .replyLost {
            condition = .good
            log("the reply was lost on the way back to the phone")
            throw BankError.timedOut
        }
        return receipt
    }

    public func receipt(forKey key: String) async throws -> Receipt? {
        let call = "GET /transfers?key=\(key.prefix(8))"
        try await reach(call)
        let found = ledger.first { $0.request.key == key }
        log("\(call): \(found.map { "found \($0.reference)" } ?? "404 never received")")
        return found
    }

    public func setCardFrozen(_ frozen: Bool) async throws {
        let call = "PUT /card {frozen: \(frozen)}"
        try await reach(call)
        cardFrozen = frozen
        log("\(call): 200")
    }

    public func signIn() async throws {
        await delay(condition)
        if condition == .offline { throw BankError.offline }
        log("POST /session: 200 signed in again")
    }

    private func log(_ line: String) {
        requests.append(line)
        if requests.count > 30 { requests.removeFirst() }
    }
}
