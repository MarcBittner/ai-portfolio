import ClaimCore
import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

enum Gateway {
    static let model: (@Sendable (String, String) async throws -> (String, String))? = {
        guard let base = ProcessInfo.processInfo.environment["LLM_GATEWAY_URL"], !base.isEmpty,
              let url = URL(string: base + "/v1/chat/completions") else { return nil }
        return { system, prompt in
            var request = URLRequest(url: url, timeoutInterval: 60)
            request.httpMethod = "POST"
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.setValue("claim-filing-ios-flow", forHTTPHeaderField: "User-Agent")
            request.httpBody = try JSONSerialization.data(withJSONObject: [
                "messages": [["role": "system", "content": system], ["role": "user", "content": prompt]],
                "max_tokens": 120,
            ])
            let (data, _) = try await URLSession.shared.data(for: request)
            let reply = try JSONDecoder().decode(Completion.self, from: data)
            guard reply.x_tier != "offline", let text = reply.choices.first?.message.content else { throw APIError.offline }
            return (text, reply.x_label ?? "language model")
        }
    }()

    private struct Completion: Decodable {
        struct Choice: Decodable { let message: Message }
        struct Message: Decodable { let content: String }
        let choices: [Choice]
        let x_label: String?
        let x_tier: String?
    }
}
