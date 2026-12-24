import Foundation

public enum BackendMode: String, Codable, Sendable {
    case good, offline, tokenExpired, errorsTwice, replyLost, fieldRenamed
}

public struct StoredClaim: Encodable, Equatable, Sendable {
    public let claimNumber: String
    public let amountCents: Int
    public let room: String
}

/// An in-memory claims REST service that can fail on purpose.
public actor DemoBackend: HTTPTransport {
    private var mode = BackendMode.good
    private var tokens: Set<String> = []
    private var issued = 0
    private var failuresLeft = 0
    private var byKey: [String: StoredClaim] = [:]
    public private(set) var claims: [StoredClaim] = []

    public init() {}

    public func set(_ mode: BackendMode) {
        self.mode = mode
        if mode == .errorsTwice { failuresLeft = 2 }
        if mode == .tokenExpired { tokens = [] }
    }

    public func current() -> BackendMode { mode }

    public func send(_ request: HTTPRequest) async throws -> HTTPResponse {
        if mode == .offline { throw APIError.offline }
        if request.path == "/v1/session" {
            issued += 1
            let token = "token-\(issued)"
            tokens.insert(token)
            return reply(200, ["accessToken": token])
        }
        guard request.method == "POST", request.path == "/v1/claims" else { return reply(404, ["error": "not found"]) }
        if mode == .tokenExpired {
            mode = .good
            tokens = []
        }
        guard let bearer = request.headers["Authorization"]?.dropFirst("Bearer ".count), tokens.contains(String(bearer)) else {
            return reply(401, ["error": "token expired"])
        }
        if mode == .errorsTwice, failuresLeft > 0 {
            failuresLeft -= 1
            return reply(503, ["error": "unavailable"])
        }
        guard let key = request.headers["Idempotency-Key"], let body = request.body,
              let claim = try? JSONDecoder().decode(NewClaim.self, from: body) else {
            return reply(400, ["error": "bad request"])
        }
        guard claim.amountCents <= 2_500_000 else {
            return reply(422, ["error": "claims over $25,000 are filed by phone"])
        }
        let existing = byKey[key]
        let stored = existing ?? StoredClaim(claimNumber: "CLM-\(1042 + claims.count)", amountCents: claim.amountCents, room: claim.room)
        if existing == nil {
            byKey[key] = stored
            claims.append(stored)
        }
        if mode == .replyLost {
            mode = .good
            throw APIError.timedOut
        }
        let status = existing == nil ? 201 : 200
        if mode == .fieldRenamed {
            return reply(status, ["claim_ref": stored.claimNumber, "status": "received", "amountCents": stored.amountCents])
        }
        return reply(status, ["claimNumber": stored.claimNumber, "status": "received", "amountCents": stored.amountCents])
    }

    private func reply(_ status: Int, _ body: [String: Any]) -> HTTPResponse {
        HTTPResponse(status: status, body: (try? JSONSerialization.data(withJSONObject: body)) ?? Data())
    }
}
