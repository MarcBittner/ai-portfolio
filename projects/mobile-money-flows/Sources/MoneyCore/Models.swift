import Foundation

public enum Money {
    /// Whole cents only; binary floating point never touches an amount.
    public static func cents(from text: String) -> Int? {
        let t = text.trimmingCharacters(in: .whitespaces)
            .replacingOccurrences(of: "$", with: "")
            .replacingOccurrences(of: ",", with: "")
        let parts = t.split(separator: ".", omittingEmptySubsequences: false)
        guard (1...2).contains(parts.count), !parts[0].isEmpty, parts[0].count <= 7,
              parts[0].allSatisfy({ $0.isASCII && $0.isNumber }), let whole = Int(parts[0]) else { return nil }
        var fraction = 0
        if parts.count == 2 {
            let f = parts[1]
            guard (1...2).contains(f.count), f.allSatisfy({ $0.isASCII && $0.isNumber }), let v = Int(f) else { return nil }
            fraction = f.count == 1 ? v * 10 : v
        }
        return whole * 100 + fraction
    }

    public static func format(_ cents: Int) -> String {
        var whole = String(abs(cents) / 100)
        var i = whole.count - 3
        while i > 0 {
            whole.insert(",", at: whole.index(whole.startIndex, offsetBy: i))
            i -= 3
        }
        let f = abs(cents) % 100
        return "\(cents < 0 ? "-" : "")$\(whole).\(f < 10 ? "0" : "")\(f)"
    }
}

public struct Draft: Codable, Equatable, Sendable {
    public var payee: String
    public var amount: String
    public var note: String
    public init(payee: String = "", amount: String = "", note: String = "") {
        self.payee = payee
        self.amount = amount
        self.note = note
    }
}

public struct TransferRequest: Codable, Equatable, Sendable {
    public let key: String
    public let payee: String
    public let cents: Int
    public let note: String
}

public struct Receipt: Codable, Equatable, Sendable {
    public let reference: String
    public let request: TransferRequest
}

public enum NetworkCondition: String, Codable, CaseIterable, Sendable {
    case good, slow, offline, replyLost, sessionExpired
}
