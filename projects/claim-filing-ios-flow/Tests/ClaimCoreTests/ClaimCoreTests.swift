import Foundation
import XCTest
@testable import ClaimCore

private let account = "A pipe burst in the kitchen last night, about $1,200 of damage."
private let good = ClaimForm(description: account, cause: "water", room: "kitchen", when: "last night", amount: "1200")

private func makeFlow(_ backend: DemoBackend) -> (ClaimFlow, ClaimsAPI, MemoryOutbox) {
    let api = ClaimsAPI(transport: backend, pause: { _ in })
    let outbox = MemoryOutbox()
    return (ClaimFlow(api: api, outbox: outbox), api, outbox)
}

private func submit(_ mode: BackendMode) async -> (Snapshot, [StoredClaim], [CallLog], PendingClaim?) {
    let backend = DemoBackend()
    let (flow, api, outbox) = makeFlow(backend)
    await backend.set(mode)
    await flow.review(good)
    await flow.submit()
    return (await flow.state, await backend.claims, await api.calls, await outbox.load())
}

final class ClaimFlowTests: XCTestCase {
    func testSubmitsOnce() async {
        let (state, claims, _, pending) = await submit(.good)
        XCTAssertEqual(state.screen, .sent)
        XCTAssertEqual(state.claim?.claimNumber, "CLM-1042")
        XCTAssertEqual(claims.count, 1)
        XCTAssertNil(pending)
    }

    func testExpiredTokenIsRefreshedOnce() async {
        let (state, claims, calls, _) = await submit(.tokenExpired)
        XCTAssertEqual(state.screen, .sent)
        XCTAssertEqual(calls.map(\.result), ["200", "401", "200", "201"])
        XCTAssertEqual(claims.count, 1)
    }

    func testRetriesServerErrorsWithTheSameKey() async {
        let (state, claims, calls, _) = await submit(.errorsTwice)
        XCTAssertEqual(state.screen, .sent)
        XCTAssertEqual(calls.map(\.result), ["200", "503", "503", "201"])
        XCTAssertEqual(Set(calls.compactMap(\.key)).count, 1)
        XCTAssertEqual(claims.count, 1)
    }

    func testLostReplyDoesNotFileTwice() async {
        let (state, claims, calls, _) = await submit(.replyLost)
        XCTAssertEqual(state.screen, .sent)
        XCTAssertEqual(calls.map(\.result), ["200", "no reply (timed out)", "200"])
        XCTAssertEqual(claims.count, 1)
    }

    func testOfflineKeepsTheClaimAndSendsItLater() async {
        let backend = DemoBackend()
        let (flow, _, outbox) = makeFlow(backend)
        await backend.set(.offline)
        await flow.review(good)
        await flow.submit()
        var state = await flow.state
        XCTAssertEqual(state.screen, .waiting)
        let saved = await outbox.load()
        XCTAssertNotNil(saved)
        await backend.set(.good)
        await flow.flush()
        state = await flow.state
        XCTAssertEqual(state.screen, .sent)
        let count = await backend.claims.count
        XCTAssertEqual(count, 1)
    }

    func testRenamedFieldShowsNoClaimNumberThenRecovers() async {
        let backend = DemoBackend()
        let (flow, _, _) = makeFlow(backend)
        await backend.set(.fieldRenamed)
        await flow.review(good)
        await flow.submit()
        var state = await flow.state
        XCTAssertEqual(state.screen, .waiting)
        XCTAssertNil(state.claim)
        XCTAssertTrue(state.message.contains("claimNumber"))
        await backend.set(.good)
        await flow.flush()
        state = await flow.state
        XCTAssertEqual(state.claim?.claimNumber, "CLM-1042")
        let count = await backend.claims.count
        XCTAssertEqual(count, 1)
    }

    func testRejectedClaimCanBeEdited() async {
        let backend = DemoBackend()
        let (flow, _, outbox) = makeFlow(backend)
        var large = good
        large.amount = "40000"
        await flow.review(large)
        await flow.submit()
        var state = await flow.state
        XCTAssertEqual(state.screen, .rejected)
        let pending = await outbox.load()
        XCTAssertNil(pending)
        await flow.edit()
        state = await flow.state
        XCTAssertEqual(state.screen, .form)
    }

    func testDoubleTapFilesOneClaim() async {
        let backend = DemoBackend()
        let (flow, _, _) = makeFlow(backend)
        await flow.review(good)
        async let first: Void = flow.submit()
        async let second: Void = flow.submit()
        _ = await (first, second)
        let count = await backend.claims.count
        XCTAssertEqual(count, 1)
    }

    func testIncompleteFormStaysOnTheForm() async {
        let (flow, _, _) = makeFlow(DemoBackend())
        await flow.review(ClaimForm())
        let state = await flow.state
        XCTAssertEqual(state.screen, .form)
        XCTAssertEqual(state.errors.count, 5)
    }

    func testMoneyParsing() {
        XCTAssertEqual(parseCents("$1,200.5"), 120050)
        XCTAssertEqual(parseCents("0.07"), 7)
        XCTAssertNil(parseCents("12.345"))
        XCTAssertNil(parseCents("-5"))
        XCTAssertNil(parseCents("0"))
    }
}

final class DrafterTests: XCTestCase {
    func testRulesReadTheAccount() {
        let draft = Drafter.rules(account)
        XCTAssertEqual(draft.form, good)
    }

    func testTwoAmountsAreNotGuessed() {
        let draft = Drafter.rules("Stolen bike worth $900 and a $200 lock from the garage")
        XCTAssertEqual(draft.form.amount, "")
        XCTAssertEqual(draft.notes.count, 1)
    }

    func testInventedValuesAreDropped() {
        let fields = ModelFields(cause: "water", room: "bathroom", when: "yesterday", amount: "5000")
        let draft = Drafter.check(fields, against: account, source: "test")
        XCTAssertEqual(draft.form, good)
        XCTAssertEqual(draft.notes.count, 3)
    }

    func testModelPlaceholdersAndUnitsAreNotFlagged() {
        let fields = ModelFields(cause: "water", room: "unknown", when: "", amount: "1,200 dollars")
        let draft = Drafter.check(fields, against: account, source: "test")
        XCTAssertEqual(draft.form, good)
        XCTAssertEqual(draft.notes, [])
    }

    func testModelMayReadACauseTheRulesMiss() {
        let fields = ModelFields(cause: "water", room: "ceiling")
        let draft = Drafter.check(fields, against: "The ceiling is dripping from upstairs", source: "test")
        XCTAssertEqual(draft.form.cause, "water")
        XCTAssertEqual(draft.form.room, "ceiling")
        XCTAssertEqual(draft.notes, ["Cause is the model's reading. Check it."])
    }

    func testReadsJSONWrappedInProse() {
        let fields = Drafter.parse("Sure:\n```json\n{\"cause\":\"fire\",\"amount\":350}\n```")
        XCTAssertEqual(fields, ModelFields(cause: "fire", amount: "350"))
    }

    func testFallsBackWhenTheModelFails() async {
        let draft = await Drafter.draft(account) { _, _ in throw APIError.timedOut }
        XCTAssertEqual(draft.source, "Built-in rules (no model available)")
        XCTAssertEqual(draft.form, good)
    }
}
