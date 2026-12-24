package outagereview;

import static outagereview.Assertions.assertEquals;
import static outagereview.Assertions.assertFalse;
import static outagereview.Assertions.assertTrue;

/** Every expected number here was worked out on paper first. The sum is in the comment. */
class SimulatorTest {
    @Test
    void readingsBeyondTheDeviceBufferAreLostForGood() {
        // 45 min / 30 s = 90 readings, and the 91st falls due in the second the cloud is back or just before
        // the first retry lands. 60 are kept, so each of 1,000 devices loses 30 or 31.
        Drill.Result r = Simulator.run(Fixtures.buffer(60), Fixtures.fleet(1000), Drill.CLOUD_UNREACHABLE);
        assertTrue(r.lost() >= 30_000 && r.lost() <= 31_000, "lost " + r.lost());
        assertFalse(r.passes());
    }

    @Test
    void aBufferThatCoversTheOutageLosesNothing() {
        Drill.Result r = Simulator.run(Fixtures.buffer(91), Fixtures.fleet(1000), Drill.CLOUD_UNREACHABLE);
        assertEquals(0, r.lost());
        assertTrue(r.passes());
    }

    @Test
    void messagesAreParkedWhenTheOutageOutlastsTheirAttempts() {
        // Received at 0, 30 and 60 s, parked at 90 s. Only messages from the last 60 s of a 600 s outage
        // still have an attempt left: 540 s x 10 readings/s = 5,400.
        Drill.Result r = Simulator.run(Fixtures.redrive(30, 3), Fixtures.fleet(300), Drill.DATABASE_DOWN);
        assertEquals(5400, r.parked(), 40);
    }

    @Test
    void enoughAttemptsCarryEveryMessageThroughTheOutage() {
        // 21 attempts, 30 s apart: the last one is 600 s after the first.
        Drill.Result r = Simulator.run(Fixtures.redrive(30, 22), Fixtures.fleet(300), Drill.DATABASE_DOWN);
        assertEquals(0, r.parked());
        assertTrue(r.passes());
    }

    @Test
    void workersWithoutAConnectionBurnAttemptsUntilMessagesAreParked() {
        // 160 workers take 16,000 messages/s, but only 40 have a connection: 4,000 stored, 12,000 refused.
        // After 6 s 4,000 of 100,000 messages are left. They need 40 workers, so all of them are stored.
        // One attempt each: 6 x 12,000 = 72,000 parked, 24,000 + 4,000 stored.
        StoreStage store = new StoreStage(Fixtures.withCap(Fixtures.redrive(30, 1), 160), Fixtures.FACTS, 160);
        store.add(100_000, 100_000);
        for (int t = 0; t < 40; t++) store.second(t, false);
        assertEquals(72_000, store.parkedRows, 1);
        assertEquals(28_000, store.storedRows, 1);
    }

    @Test
    void failedMessagesFillTheInFlightLimitAndStopTheQueue() {
        // 1,000,000 messages, 12,000 refused a second and hidden for 200 s: after 10 s 120,000 are in flight,
        // the queue hands out nothing more, and only 10 x 4,000 are stored.
        StoreStage store = new StoreStage(Fixtures.withCap(Fixtures.redrive(200, 3), 160), Fixtures.FACTS, 160);
        store.add(1_000_000, 1_000_000);
        for (int t = 0; t < 199; t++) store.second(t, false);
        assertEquals(40_000, store.storedRows, 4_000);
    }

    @Test
    void aCapAtTheConnectionLimitParksNothingAndDrainsAtTheExpectedRate() {
        // 40 workers x 10 messages / 0.1 s = 4,000 messages/s. 400,000 messages take 100 s.
        StoreStage store = new StoreStage(Fixtures.cap(40), Fixtures.FACTS, 40);
        store.add(400_000, 400_000);
        for (int t = 0; t < 99; t++) store.second(t, false);
        assertTrue(store.waitingRows > 0);
        for (int t = 99; t < 102; t++) store.second(t, false);
        assertEquals(0, store.waitingRows, 1e-3);
        assertEquals(0, store.parkedRows);
    }

    @Test
    void tooManyWritersPushEveryCallPastTheFunctionTimeout() {
        // 40 writers x 250 rows / 300 rows/s = 33 s, over the 30 s timeout: nothing is stored.
        // 30 writers x 250 rows / 300 rows/s = 25 s: 300 rows/s are stored.
        Facts slow = new Facts(10, 1000, 45, 10, 60, 72, 100, 0, 0, 300, 300, "db.t4g.micro", false);
        StoreStage many = new StoreStage(Fixtures.cap(40), slow, 40);
        many.add(100_000, 2_500_000);
        for (int t = 0; t < 20; t++) many.second(t, false);
        assertEquals(0, many.storedRows);
        assertTrue(many.timedOutCalls > 0);

        StoreStage fewer = new StoreStage(Fixtures.cap(30), slow, 30);
        fewer.add(100_000, 2_500_000);
        for (int t = 0; t < 20; t++) fewer.second(t, false);
        assertEquals(6000, fewer.storedRows, 1);
    }

    @Test
    void aFleetOnTheClockIsTurnedAwayThoughItsAverageRateFits() {
        // 40,000 devices / 30 s = 1,333 requests/s, under the limit of 2,000. But all come in one second:
        // 2,000 + 1,000 burst get in and 37,000 are turned away, so the fleet falls behind on a normal day.
        Drill.Result clock = Simulator.run(Fixtures.gateway(true, false, 2000, 1000), Fixtures.fleet(40_000), Drill.NORMAL_DAY);
        assertEquals(40_000, clock.peakRequests());
        assertFalse(clock.passes());

        Drill.Result spread = Simulator.run(Fixtures.gateway(false, true, 2000, 1000), Fixtures.fleet(40_000), Drill.NORMAL_DAY);
        assertEquals(0, spread.turnedAway());
        assertTrue(spread.passes());
    }

    @Test
    void theSameDrillGivesTheSameAnswer() {
        Design d = Fixtures.gateway(true, true, 2000, 1000);
        assertEquals(Simulator.run(d, Fixtures.fleet(5000), Drill.CLOUD_UNREACHABLE),
                Simulator.run(d, Fixtures.fleet(5000), Drill.CLOUD_UNREACHABLE));
    }
}
