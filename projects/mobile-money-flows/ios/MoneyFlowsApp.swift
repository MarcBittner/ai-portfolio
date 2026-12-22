import MoneyCore
import SwiftUI

@main
struct MoneyFlowsApp: App {
    @StateObject private var model = AppModel()
    @Environment(\.scenePhase) private var phase

    var body: some Scene {
        WindowGroup {
            Group {
                if let app = model.app {
                    ScreenView(app: app, send: model.send)
                } else {
                    ProgressView()
                }
            }
            .task {
                await model.load()
                model.send(.relaunch)
            }
            .onChange(of: phase) { _, new in
                if new == .active, model.app?.screen == .unknown { model.send(.checkAgain) }
            }
        }
    }
}
