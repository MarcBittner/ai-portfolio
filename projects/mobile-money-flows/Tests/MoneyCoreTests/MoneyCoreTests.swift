import XCTest
@testable import MoneyCore

private final class Keys: @unchecked Sendable {
    private var n = 0
    func next() -> String { n += 1; return "key-\(n)" }
}

final class MoneyCoreTests: XCTestCase {
    private var bank = SimulatedBank()
    private var store = MemoryPendingStore()
    private var flow: AppFlow!

    override func setUp() async throws {
        let keys = Keys()
        bank = SimulatedBank()
        store = MemoryPendingStore()
        flow = AppFlow(bank: bank, store: store, newKey: { keys.next() })
        await flow.start(.register(name: "Sam", phone: "555 010 4477"))?.value
        await flow.start(.verify(code: AppFlow.demoCode))?.value
    }

    private func reviewed(_ amount: String = "40") async {
        await flow.start(.startTransfer)?.value
        await flow.start(.review(Draft(payee: "Aina", amount: amount)))?.value
    }

    private func run(_ intent: Intent) async -> Snapshot {
        await flow.start(intent)?.value
        return await flow.snapshot()
    }

    private func debits() async -> Int { await bank.ledger.count }

    func testAmountsAreExactCentsAndJunkIsRejected() {
        XCTAssertEqual(Money.cents(from: "$1,204.5"), 120_450)
        XCTAssertEqual(Money.cents(from: "0.29"), 29)
        for junk in ["", "-4", "1.999", "1e5", "ten", ".5", "99999999999999999999"] {
            XCTAssertNil(Money.cents(from: junk), junk)
        }
        XCTAssertEqual(Money.format(248_300), "$2,483.00")
    }

    func testSecondTapWhileSendingIsIgnored() async {
        await reviewed()
        let first = await flow.start(.confirm)
        let second = await flow.start(.confirm)
        XCTAssertNil(second)
        await first?.value
        let count = await debits()
        XCTAssertEqual(count, 1)
    }

    func testLostReplyIsResolvedWithoutASecondDebit() async {
        await reviewed()
        await bank.setCondition(.replyLost)
        let s = await run(.confirm)
        XCTAssertEqual(s.screen, .sent)
        XCTAssertEqual(s.balance, "$2,443.00")
        XCTAssertEqual(s.points, 40)
        let count = await debits()
        XCTAssertEqual(count, 1)
    }

    func testOfflineSendSaysNothingLeftAndRetryReusesTheKey() async {
        await reviewed()
        await bank.setCondition(.offline)
        let failed = await run(.confirm)
        XCTAssertEqual(failed.screen, .failed)
        let empty = await debits()
        XCTAssertEqual(empty, 0)
        await bank.setCondition(.good)
        let sent = await run(.retry)
        XCTAssertEqual(sent.screen, .sent)
        let keys = await bank.ledger.map(\.request.key)
        XCTAssertEqual(keys, ["key-1"])
    }

    func testRelaunchAfterADebitShowsTheReceipt() async throws {
        await reviewed()
        let pending = TransferRequest(key: "key-1", payee: "Aina", cents: 4000, note: "")
        _ = try await bank.submit(pending)
        store.save(pending)
        let s = await run(.relaunch)
        XCTAssertEqual(s.screen, .sent)
        XCTAssertNil(store.load())
        let count = await debits()
        XCTAssertEqual(count, 1)
    }

    func testColdStartChecksTheSavedTransferBeforeAnythingElse() async throws {
        let pending = TransferRequest(key: "key-9", payee: "Ben", cents: 700, note: "")
        _ = try await bank.submit(pending)
        store.save(pending)
        let fresh = AppFlow(bank: bank, store: store)
        await fresh.start(.relaunch)?.value
        let s = await fresh.snapshot()
        XCTAssertEqual(s.screen, .sent)
        let count = await debits()
        XCTAssertEqual(count, 1)
    }

    func testRelaunchWhileOfflineStaysUnknownAndOffersNoResend() async {
        await reviewed()
        store.save(TransferRequest(key: "key-1", payee: "Aina", cents: 4000, note: ""))
        await bank.setCondition(.offline)
        let s = await run(.relaunch)
        XCTAssertEqual(s.screen, .unknown)
        for intent in [Intent.retry, .confirm, .startTransfer, .home] {
            let after = await run(intent)
            XCTAssertEqual(after.screen, .unknown, "\(intent)")
        }
        await bank.setCondition(.good)
        let checked = await run(.checkAgain)
        XCTAssertEqual(checked.screen, .failed)
    }

    func testExpiredSessionKeepsTheDraftAndKey() async {
        await reviewed()
        await bank.setCondition(.sessionExpired)
        let out = await run(.confirm)
        XCTAssertEqual(out.screen, .signIn)
        let back = await run(.signIn)
        XCTAssertEqual(back.screen, .review)
        XCTAssertEqual(back.draft.amount, "40")
        _ = await run(.confirm)
        let keys = await bank.ledger.map(\.request.key)
        XCTAssertEqual(keys, ["key-1"])
    }

    func testEditingAfterReviewMintsANewKey() async {
        await reviewed()
        await flow.start(.edit)?.value
        await flow.start(.review(Draft(payee: "Ben", amount: "12")))?.value
        _ = await run(.confirm)
        let keys = await bank.ledger.map(\.request.key)
        XCTAssertEqual(keys, ["key-2"])
    }

    func testDeclinedTransferLeavesTheBalance() async {
        await reviewed("4999")
        let s = await run(.confirm)
        XCTAssertEqual(s.screen, .failed)
        XCTAssertEqual(s.balance, "$2,483.00")
        XCTAssertNil(store.load())
    }

    func testAssistantFillsADraftButNeverSends() async {
        let s = await run(.ask("Send $18.50 to ben for lunch"))
        XCTAssertEqual(s.screen, .compose)
        XCTAssertEqual(s.draft, Draft(payee: "Ben", amount: "18.50", note: "lunch"))
        let count = await debits()
        XCTAssertEqual(count, 0)
    }

    func testAssistantAsksInsteadOfGuessing() {
        let two = Assistant.draft(from: "send 20 or 30 to Aina", payees: AppFlow.payees)
        XCTAssertEqual(two.draft.amount, "")
        XCTAssertEqual(two.missing, ["the amount"])
        XCTAssertEqual(Assistant.draft(from: "pay Aina and Ben 5", payees: AppFlow.payees).missing, ["who it is for"])
    }

    func testCardFreezeRollsBackWhenTheNetworkFails() async {
        await flow.start(.openCard)?.value
        await bank.setCondition(.offline)
        let task = await flow.start(.setCardFrozen(true))
        await task?.value
        let s = await flow.snapshot()
        XCTAssertFalse(s.cardFrozen)
        XCTAssertFalse(s.cardBusy)
        XCTAssertNotNil(s.message)
    }
}
