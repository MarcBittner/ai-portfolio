import Foundation

public enum Cause: String, Codable, CaseIterable, Sendable {
    case water, fire, theft, storm, other
}

public struct ClaimForm: Codable, Equatable, Sendable {
    public var description = ""
    public var cause = ""
    public var room = ""
    public var when = ""
    public var amount = ""

    public init(description: String = "", cause: String = "", room: String = "", when: String = "", amount: String = "") {
        self.description = description
        self.cause = cause
        self.room = room
        self.when = when
        self.amount = amount
    }
}

/// Money is whole cents, never a Double.
public struct NewClaim: Codable, Equatable, Sendable {
    public let description: String
    public let cause: Cause
    public let room: String
    public let when: String
    public let amountCents: Int
}

public struct Claim: Codable, Equatable, Sendable {
    public let claimNumber: String
    public let status: String
    public let amountCents: Int
}

public struct FormError: Error, Equatable {
    public let messages: [String]
}

public func parseCents(_ text: String) -> Int? {
    let clean = text.replacingOccurrences(of: "$", with: "").replacingOccurrences(of: ",", with: "")
        .trimmingCharacters(in: .whitespaces)
    let parts = clean.split(separator: ".", omittingEmptySubsequences: false)
    guard (1...2).contains(parts.count), (1...7).contains(parts[0].count),
          parts.allSatisfy({ $0.allSatisfy { $0.isASCII && $0.isNumber } }),
          let whole = Int(parts[0]) else { return nil }
    var cents = 0
    if parts.count == 2 {
        guard (1...2).contains(parts[1].count), let fraction = Int(parts[1]) else { return nil }
        cents = parts[1].count == 1 ? fraction * 10 : fraction
    }
    let total = whole * 100 + cents
    return total > 0 ? total : nil
}

extension ClaimForm {
    public func validated() throws -> NewClaim {
        var messages: [String] = []
        let text = description.trimmingCharacters(in: .whitespacesAndNewlines)
        if text.isEmpty { messages.append("Say what happened.") }
        let chosen = Cause(rawValue: cause)
        if chosen == nil { messages.append("Choose a cause.") }
        if room.trimmingCharacters(in: .whitespaces).isEmpty { messages.append("Say where it happened.") }
        if when.trimmingCharacters(in: .whitespaces).isEmpty { messages.append("Say when it happened.") }
        let cents = parseCents(amount)
        if cents == nil { messages.append("Enter an estimated cost, such as 1200 or 1200.50.") }
        guard messages.isEmpty, let chosen, let cents else { throw FormError(messages: messages) }
        return NewClaim(description: text, cause: chosen, room: room, when: when, amountCents: cents)
    }
}
