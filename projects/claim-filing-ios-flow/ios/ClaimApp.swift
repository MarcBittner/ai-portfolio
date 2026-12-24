import ClaimCore
import SwiftUI

@main
struct ClaimApp: App {
    @State private var model = ClaimModel(flow: ClaimFlow(
        api: ClaimsAPI(transport: URLSessionTransport(baseURL: URL(string: "https://claims.example.com")!)),
        outbox: FileOutbox()))

    var body: some Scene {
        WindowGroup { ClaimScreens(model: model) }
    }
}
