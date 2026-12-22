import Foundation

/// Rule-based stand-in for a language model. Its output is only ever a draft that a person confirms.
public enum Assistant {
    public static func draft(from sentence: String, payees: [String]) -> (draft: Draft, missing: [String]) {
        let words = sentence.split(whereSeparator: \.isWhitespace).map(String.init)
        var draft = Draft()
        let amounts = words.compactMap { word -> String? in
            let w = word.trimmingCharacters(in: CharacterSet(charactersIn: ".,!?"))
            return Money.cents(from: w) != nil ? w.replacingOccurrences(of: "$", with: "") : nil
        }
        // Two amounts is ambiguous, so ask rather than pick one.
        if amounts.count == 1 { draft.amount = amounts[0] }
        let lowered = words.map { $0.lowercased().trimmingCharacters(in: .punctuationCharacters) }
        let named = payees.filter { lowered.contains($0.lowercased()) }
        if named.count == 1 { draft.payee = named[0] }
        if let i = lowered.firstIndex(of: "for"), i + 1 < words.count {
            draft.note = words[(i + 1)...].joined(separator: " ")
        }
        var missing: [String] = []
        if draft.payee.isEmpty { missing.append("who it is for") }
        if draft.amount.isEmpty { missing.append("the amount") }
        return (draft, missing)
    }
}
