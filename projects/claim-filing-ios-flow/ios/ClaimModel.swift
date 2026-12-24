import ClaimCore
import Observation

@MainActor @Observable
final class ClaimModel {
    private let flow: ClaimFlow
    private(set) var state = Snapshot()
    private(set) var busy = false
    var form = ClaimForm()

    init(flow: ClaimFlow) { self.flow = flow }

    func draft() async {
        let text = form.description
        await run { flow in await flow.apply(Drafter.rules(text)) }
    }

    func review() async {
        let form = form
        await run { flow in await flow.review(form) }
    }

    func edit() async { await run { flow in await flow.edit() } }
    func submit() async { await run { flow in await flow.submit() } }
    func flush() async { await run { flow in await flow.flush() } }
    func startOver() async { await run { flow in await flow.startOver() } }

    private func run(_ work: @Sendable (ClaimFlow) async -> Void) async {
        busy = true
        defer { busy = false }
        await work(flow)
        state = await flow.state
        form = state.form
    }
}
