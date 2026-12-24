import Foundation

public struct Draft: Equatable, Sendable {
    public var form: ClaimForm
    public var notes: [String]
    public var source: String
}

/// A language model returns this; `Drafter.check` decides what of it reaches the form.
public struct ModelFields: Decodable, Equatable, Sendable {
    public var cause: String?
    public var room: String?
    public var when: String?
    public var amount: String?

    public init(cause: String? = nil, room: String? = nil, when: String? = nil, amount: String? = nil) {
        self.cause = cause
        self.room = room
        self.when = when
        self.amount = amount
    }

    enum CodingKeys: String, CodingKey { case cause, room, when, amount }

    public init(from decoder: any Decoder) throws {
        let values = try decoder.container(keyedBy: CodingKeys.self)
        cause = try? values.decode(String.self, forKey: .cause)
        room = try? values.decode(String.self, forKey: .room)
        when = try? values.decode(String.self, forKey: .when)
        if let number = try? values.decode(Int.self, forKey: .amount) {
            amount = String(number)
        } else if let number = try? values.decode(Double.self, forKey: .amount) {
            amount = String(format: "%.2f", number)
        } else {
            amount = try? values.decode(String.self, forKey: .amount)
        }
    }
}

public enum Drafter {
    public static let instructions = """
    Read a policyholder's account of property damage. Reply with JSON only: {"cause":"water|fire|theft|storm|other",\
    "room":"","when":"","amount":""}. Copy room, when and amount word for word from the account. \
    Use an empty string for anything the account does not say.
    """

    private static let causes: [(Cause, [String])] = [
        (.water, ["water", "leak", "burst", "flood", "pipe"]),
        (.fire, ["fire", "smoke", "burn"]),
        (.theft, ["stole", "theft", "broke in", "break-in", "burgl"]),
        (.storm, ["storm", "hail", "wind", "lightning"]),
    ]
    private static let rooms = ["kitchen", "bathroom", "bedroom", "living room", "basement", "garage", "roof", "attic", "office", "hallway"]
    private static let times = ["this morning", "last night", "yesterday", "today", "last week", "on monday", "on tuesday",
                                "on wednesday", "on thursday", "on friday", "on saturday", "on sunday"]

    public static func amounts(in text: String) -> [String] {
        let number = #"[0-9]{1,3}(,[0-9]{3})+(\.[0-9]{1,2})?|[0-9]+(\.[0-9]{1,2})?"#
        let pattern = "\\$ ?(\(number))|(\(number)) ?(dollars|usd)"
        guard let regex = try? NSRegularExpression(pattern: pattern, options: .caseInsensitive) else { return [] }
        let whole = text as NSString
        return regex.matches(in: text, range: NSRange(location: 0, length: whole.length)).map { match in
            whole.substring(with: match.range).filter { $0.isNumber || $0 == "." }
        }
    }

    public static func rules(_ text: String, source: String = "Built-in rules (no model)") -> Draft {
        let low = text.lowercased()
        var form = ClaimForm(description: text)
        var notes: [String] = []
        let found = causes.filter { $0.1.contains { low.contains($0) } }.map(\.0)
        if found.count == 1 { form.cause = found[0].rawValue }
        if found.count > 1 { notes.append("Cause left blank: the account fits more than one.") }
        form.room = rooms.first { low.contains($0) } ?? ""
        form.when = times.first { low.contains($0) } ?? ""
        let values = Set(amounts(in: text))
        if values.count == 1 { form.amount = values.first! }
        if values.count > 1 { notes.append("Cost left blank: the account gives more than one amount.") }
        return Draft(form: form, notes: notes, source: source)
    }

    /// A value is kept only if the person's own words contain it.
    public static func check(_ fields: ModelFields, against text: String, source: String) -> Draft {
        var draft = rules(text, source: source)
        let low = text.lowercased()
        func said(_ value: String?, _ name: String) -> String? {
            guard let value = value?.trimmingCharacters(in: .whitespaces).lowercased(),
                  !["", "unknown", "none", "n/a", "null"].contains(value) else { return nil }
            let word = "(?<![a-z0-9])" + NSRegularExpression.escapedPattern(for: value) + "(?![a-z0-9])"
            if value.count <= 40, low.range(of: word, options: .regularExpression) != nil { return value }
            draft.notes.append("Model's \(name) \"\(value.prefix(40))\" is not in your words, so it was not used.")
            return nil
        }
        if let room = said(fields.room, "room") { draft.form.room = room }
        if let when = said(fields.when, "time") { draft.form.when = when }
        let written = fields.amount?.lowercased().replacingOccurrences(of: "dollars", with: "").replacingOccurrences(of: "usd", with: "")
        if let raw = written?.trimmingCharacters(in: .whitespaces), !raw.isEmpty {
            let values = Set(amounts(in: text).compactMap(parseCents))
            if let cents = parseCents(raw), !values.contains(cents) {
                draft.notes.append("Model's cost \"\(raw.prefix(20))\" is not an amount you wrote, so it was not used.")
            }
        }
        if let cause = fields.cause.flatMap({ Cause(rawValue: $0.lowercased()) }) {
            if draft.form.cause.isEmpty, cause != .other {
                draft.form.cause = cause.rawValue
                draft.notes.append("Cause is the model's reading. Check it.")
            } else if !draft.form.cause.isEmpty, cause.rawValue != draft.form.cause {
                draft.notes.append("The model read the cause as \(cause.rawValue). Check it.")
            }
        }
        return draft
    }

    public static func parse(_ reply: String) -> ModelFields? {
        guard let start = reply.firstIndex(of: "{"), let end = reply.lastIndex(of: "}"), start < end else { return nil }
        return try? JSONDecoder().decode(ModelFields.self, from: Data(reply[start...end].utf8))
    }

    public static func draft(_ text: String, model: (@Sendable (String, String) async throws -> (String, String))?) async -> Draft {
        guard let model else { return rules(text) }
        do {
            let (reply, label) = try await model(instructions, text)
            guard let fields = parse(reply) else { return rules(text, source: "Built-in rules (the model's reply was unreadable)") }
            return check(fields, against: text, source: label)
        } catch {
            return rules(text, source: "Built-in rules (no model available)")
        }
    }
}
