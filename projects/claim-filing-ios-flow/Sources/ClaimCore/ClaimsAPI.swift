import Foundation

public struct HTTPRequest: Sendable {
    public let method: String
    public let path: String
    public var headers: [String: String]
    public var body: Data?

    public init(method: String, path: String, headers: [String: String] = [:], body: Data? = nil) {
        self.method = method
        self.path = path
        self.headers = headers
        self.body = body
    }
}

public struct HTTPResponse: Sendable {
    public let status: Int
    public let body: Data

    public init(status: Int, body: Data) {
        self.status = status
        self.body = body
    }
}

public protocol HTTPTransport: Sendable {
    /// Throws `APIError.offline` or `APIError.timedOut` when no response arrives.
    func send(_ request: HTTPRequest) async throws -> HTTPResponse
}

public enum APIError: Error, Equatable {
    case offline
    case timedOut
    case unauthorized
    case server(Int)
    case rejected(String)
    case unreadable(String)
}

public struct CallLog: Encodable, Equatable, Sendable {
    public let request: String
    public let result: String
    public let key: String?
}

private struct Token: Decodable { let accessToken: String }
private struct Problem: Decodable { let error: String }

public actor ClaimsAPI {
    private let transport: any HTTPTransport
    private let pause: @Sendable (Int) async -> Void
    private var token: String?
    public private(set) var calls: [CallLog] = []
    public static let attempts = 3

    public init(transport: any HTTPTransport,
                pause: @escaping @Sendable (Int) async -> Void = { try? await Task.sleep(for: .milliseconds(200 << $0)) }) {
        self.transport = transport
        self.pause = pause
    }

    /// Every attempt carries the same key, so the server can answer a repeat with the first claim.
    public func submit(_ claim: NewClaim, key: String) async throws -> Claim {
        let body = try JSONEncoder().encode(claim)
        var attempt = 0
        var refreshed = false
        while true {
            do {
                let request = HTTPRequest(method: "POST", path: "/v1/claims", headers: [
                    "Authorization": "Bearer \(try await accessToken())",
                    "Content-Type": "application/json",
                    "Idempotency-Key": key,
                ], body: body)
                let response = try await send(request, key: key)
                switch response.status {
                case 200, 201:
                    return try decode(Claim.self, response.body)
                case 401:
                    token = nil
                    if refreshed { throw APIError.unauthorized }
                    refreshed = true
                    continue
                case 500...599:
                    throw APIError.server(response.status)
                default:
                    let problem = try? JSONDecoder().decode(Problem.self, from: response.body)
                    throw APIError.rejected(problem?.error ?? "HTTP \(response.status)")
                }
            } catch let error as APIError {
                switch error {
                case .timedOut, .server:
                    attempt += 1
                    if attempt >= Self.attempts { throw error }
                    await pause(attempt)
                default:
                    throw error
                }
            }
        }
    }

    private func accessToken() async throws -> String {
        if let token { return token }
        let response = try await send(HTTPRequest(method: "POST", path: "/v1/session"), key: nil)
        guard response.status == 200 else { throw APIError.server(response.status) }
        let fresh = try decode(Token.self, response.body).accessToken
        token = fresh
        return fresh
    }

    private func send(_ request: HTTPRequest, key: String?) async throws -> HTTPResponse {
        let line = "\(request.method) \(request.path)"
        do {
            let response = try await transport.send(request)
            record(line, "\(response.status)", key)
            return response
        } catch {
            record(line, error as? APIError == .timedOut ? "no reply (timed out)" : "no connection", key)
            throw error
        }
    }

    private func record(_ request: String, _ result: String, _ key: String?) {
        calls.append(CallLog(request: request, result: result, key: key.map { String($0.prefix(8)) }))
        if calls.count > 12 { calls.removeFirst(calls.count - 12) }
    }

    private func decode<T: Decodable>(_ type: T.Type, _ data: Data) throws -> T {
        do {
            return try JSONDecoder().decode(type, from: data)
        } catch let DecodingError.keyNotFound(codingKey, _) {
            throw APIError.unreadable("the field \"\(codingKey.stringValue)\" is missing")
        } catch {
            throw APIError.unreadable("the reply is not in the expected shape")
        }
    }
}
