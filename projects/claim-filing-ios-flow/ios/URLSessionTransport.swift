import ClaimCore
import Foundation

struct URLSessionTransport: HTTPTransport {
    let baseURL: URL
    var session = URLSession.shared

    func send(_ request: HTTPRequest) async throws -> HTTPResponse {
        var outgoing = URLRequest(url: baseURL.appending(path: request.path), timeoutInterval: 15)
        outgoing.httpMethod = request.method
        outgoing.httpBody = request.body
        request.headers.forEach { outgoing.setValue($1, forHTTPHeaderField: $0) }
        do {
            let (data, response) = try await session.data(for: outgoing)
            return HTTPResponse(status: (response as? HTTPURLResponse)?.statusCode ?? 0, body: data)
        } catch let error as URLError where error.code == .notConnectedToInternet {
            throw APIError.offline
        } catch {
            // Anything else may have reached the server, so the caller retries with the same key.
            throw APIError.timedOut
        }
    }
}
