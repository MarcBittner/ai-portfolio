package mergecheck;

import static mergecheck.Handlers.COUNTER;
import static mergecheck.Handlers.ONE;
import static mergecheck.Handlers.TWO;
import static mergecheck.Handlers.check;
import static mergecheck.Handlers.listener;
import static mergecheck.Handlers.row;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import org.junit.jupiter.api.Test;

class BenchTest {
    @Test
    void theSampleWorksUntilSomethingGoesWrong() {
        var r = new Bench(Handlers.sample()).report();
        assertFalse(r.merge());
        assertEquals("41 of 92", r.wrong() + " of " + r.tried());
        assertEquals(0, row(r, "plain").wrong());
        assertEquals(0, row(r, "again").wrong());
        // 10 lamps, 3 taken, the process dies before the reservation is written, 3 taken again: 4 and not 7.
        assertEquals("stock LAMP: on_hand is 4, should be 7", row(r, "die").example());
        assertEquals(List.of("plain", "again"), r.rows().stream().filter(x -> x.wrong() == 0).map(Bench.Row::id).toList());
        assertEquals(List.of(), r.notRun());
    }

    @Test
    void theReplayShowsTheStockTakenTwice() {
        var bench = new Bench(Handlers.sample());
        var r = bench.replay(row(bench.report(), "die").trial());
        assertEquals(List.of("stock LAMP: on_hand 10 → 7", "stock LAMP: on_hand 7 → 4"), r.steps().stream().flatMap(s -> s.saved().stream()).filter(s -> s.startsWith("stock")).toList());
        assertEquals(1, r.steps().stream().filter(s -> s.mark().equals("die") && s.line() == 44).toList().size());
        assertEquals(43L, r.steps().get(2).line());
        assertEquals(List.of("stock LAMP: on_hand is 4, should be 7"), r.says());
    }

    @Test
    void readingAndWritingInTwoStepsLosesOneOfTwoChanges() {
        String members = """
            @KafkaListener(topics = "t")
            void on(E e) {
                int v = jdbc.queryForObject("SELECT v FROM counter WHERE id = 'c'", Integer.class);
                jdbc.update("UPDATE counter SET v = ? WHERE id = 'c'", v + e.n());
            }
            """;
        var pair = row(check(members, COUNTER, TWO), "pair");
        // A stops after its read. B then does one or both of its steps. A writes 1 each time, or B does. Both ways round: 4.
        assertEquals(4, pair.tried());
        assertEquals(4, pair.wrong());
        assertEquals("counter c: v is 1, should be 2", pair.example());
    }

    @Test
    void aRowLockMakesTheSecondConsumerWait() {
        String members = """
            @Transactional
            @KafkaListener(topics = "t")
            public void on(E e) {
                int v = jdbc.queryForObject("SELECT v FROM counter WHERE id = 'c' FOR UPDATE", Integer.class);
                jdbc.update("UPDATE counter SET v = ? WHERE id = 'c'", v + e.n());
            }
            """;
        var bench = new Bench(new Bench.Input(listener(members), COUNTER, TWO));
        assertEquals(0, row(bench.report(), "pair").wrong());
        var steps = bench.replay("pair:0:1:1:1").steps();
        assertTrue(steps.stream().anyMatch(s -> s.consumer().equals("B") && s.mark().equals("wait")));
        assertTrue(steps.stream().anyMatch(s -> s.consumer().equals("B") && s.result().equals("1 (after waiting for the lock)")));
    }

    @Test
    void aDeadlockEndsWithOneLoserThatIsDeliveredAgain() {
        String members = """
            @Transactional
            @KafkaListener(topics = "t")
            public void on(E e) {
                String first = e.n() == 1 ? "c" : "d";
                String second = e.n() == 1 ? "d" : "c";
                jdbc.update("UPDATE counter SET v = v + 1 WHERE id = ?", first);
                jdbc.update("UPDATE counter SET v = v + 1 WHERE id = ?", second);
            }
            """;
        var bench = new Bench(new Bench.Input(listener(members), COUNTER, "{\"id\":\"E-1\",\"n\":1}\n{\"id\":\"E-2\",\"n\":2}"));
        assertEquals(0, row(bench.report(), "pair").wrong());
        var steps = bench.replay("pair:0:1:1:1").steps();
        assertTrue(steps.stream().anyMatch(s -> s.result().startsWith("deadlock")));
        assertTrue(steps.stream().anyMatch(s -> s.attempt() == 2));
    }

    @Test
    void anEventThatIsAddedTwiceIsFound() {
        var r = check("""
            @KafkaListener(topics = "t")
            void on(E e) {
                jdbc.update("UPDATE counter SET v = v + ? WHERE id = 'c'", e.n());
            }
            """, COUNTER, ONE);
        assertEquals("counter c: v is 2, should be 1", row(r, "again").example());
        assertEquals(0, row(r, "die").wrong());
    }


    /** The second write is not repeatable, so what is left of the first try shows. */
    private static Bench.Row dies(String members) {
        return row(check(members, COUNTER, ONE), "die");
    }

    @Test
    void transactionalOnACallWithinTheClassDoesNothing() {
        String inside = """
            @KafkaListener(topics = "t")
            public void on(E e) { %s(e); }
            @Transactional
            public void work(E e) {
                int v = jdbc.queryForObject("SELECT v FROM counter WHERE id = 'd'", Integer.class);
                jdbc.update("UPDATE counter SET v = v + 1 WHERE id = 'c'");
                jdbc.update("UPDATE counter SET v = v + 1 WHERE id = 'd'");
            }
            """;
        assertTrue(dies(inside.formatted("work")).wrong() > 0);
        assertTrue(dies(inside.formatted("this.work")).wrong() > 0);
        assertEquals(0, dies(inside.replace("@KafkaListener", "@Transactional @KafkaListener").formatted("work")).wrong());
    }

    @Test
    void transactionalOnAnotherBeanWorks() {
        String source = """
            @Component class L {
                private final Work work;
                @KafkaListener(topics = "t") public void on(E e) { work.all(e); }
            }
            @Service class Work {
                private final JdbcTemplate jdbc;
                @Transactional public void all(E e) {
                    jdbc.update("UPDATE counter SET v = v + 1 WHERE id = 'c'");
                    jdbc.update("UPDATE counter SET v = v + 1 WHERE id = 'd'");
                }
            }
            record E(String id, int n) {}
            """;
        assertEquals(0, row(new Bench(new Bench.Input(source, COUNTER, ONE)).report(), "die").wrong());
        assertTrue(row(new Bench(new Bench.Input(source.replace("@Transactional ", ""), COUNTER, ONE)).report(), "die").wrong() > 0);
    }

    @Test
    void aTransactionTemplateWorksToo() {
        assertEquals(0, dies("""
            private final TransactionTemplate tx;
            @KafkaListener(topics = "t")
            public void on(E e) {
                tx.executeWithoutResult(s -> {
                    jdbc.update("UPDATE counter SET v = v + 1 WHERE id = 'c'");
                    jdbc.update("UPDATE counter SET v = v + 1 WHERE id = 'd'");
                });
            }
            """).wrong());
    }

    @Test
    void aCheckedExceptionCommitsUnlessToldOtherwise() {
        String members = """
            @Transactional%s
            @KafkaListener(topics = "t")
            public void on(E e) throws Exception {
                jdbc.update("UPDATE counter SET v = v + 1 WHERE id = 'c'");
                try {
                    kafka.send("out", "x").get();
                } catch (ExecutionException x) {
                    throw new IOException("no broker");
                }
            }
            """;
        assertEquals("counter c: v is 2, should be 1", row(check(members.formatted(""), COUNTER, ONE), "broker").example());
        assertEquals(0, row(check(members.formatted("(rollbackFor = Exception.class)"), COUNTER, ONE), "broker").wrong());
    }

    @Test
    void aSendThatNobodyWaitsForIsLostInSilence() {
        String members = """
            @KafkaListener(topics = "t")
            public void on(E e) { kafka.send("out", e.id(), "x")%s; }
            """;
        assertEquals("Message never sent: out [E-1] x", row(check(members.formatted(""), COUNTER, ONE), "broker").example());
        assertEquals(0, row(check(members.formatted(".join()"), COUNTER, ONE), "broker").wrong());
    }

    @Test
    void aMessageSentTwiceIsANoteAndNotAFault() {
        var r = check("@KafkaListener(topics = \"t\") public void on(E e) { kafka.send(\"out\", e.id(), \"x\").join(); }", COUNTER, ONE);
        assertTrue(r.merge());
        assertTrue(r.notes().get(0).contains("goes out twice"));
    }

    @Test
    void anEventAcknowledgedTooEarlyIsLostInACrash() {
        String early = "ack.acknowledge(); jdbc.update(\"UPDATE counter SET v = 1 WHERE id = 'c'\");";
        String late = "jdbc.update(\"UPDATE counter SET v = 1 WHERE id = 'c'\"); ack.acknowledge();";
        String members = "@KafkaListener(topics = \"t\") public void on(E e, Acknowledgment ack) { %s }";
        assertEquals("counter c: v is 0, should be 1", dies(members.formatted(early)).example());
        assertEquals(0, dies(members.formatted(late)).wrong());
    }

    @Test
    void aCrashDoesNotRunCatchOrFinally() {
        String members = """
            @KafkaListener(topics = "t")
            public void on(E e) {
                try {
                    jdbc.queryForObject("SELECT v FROM counter WHERE id = 'c'", Integer.class);
                } catch (Exception x) {
                    jdbc.update("UPDATE counter SET v = 9 WHERE id = 'c'");
                } finally {
                    jdbc.update("UPDATE counter SET v = v + 0 WHERE id = 'd'");
                }
            }
            """;
        var steps = new Bench(new Bench.Input(listener(members), COUNTER, ONE)).replay("die:0:0").steps();
        assertEquals("die", steps.get(0).mark());
        assertEquals(2, steps.get(1).attempt());
    }

    @Test
    void linesThatNoEventReachesAreNamed() {
        var r = check("""
            @KafkaListener(topics = "t")
            public void on(E e) {
                if (e.n() > 5) {
                    jdbc.update("UPDATE counter SET v = 0 WHERE id = 'c'");
                }
            }
            """, COUNTER, ONE);
        assertEquals(List.of(9L), r.notRun());
    }

    @Test
    void aHandlerThatFailsWithoutTroubleIsSaidSo() {
        var e = assertThrows(Unsupported.class, () -> check("@KafkaListener(topics = \"t\") public void on(E e) { throw new IllegalStateException(\"no\"); }", COUNTER, ONE));
        assertTrue(e.getMessage().startsWith("The handler fails without any trouble. Event E-1"));
    }

    @Test
    void theSameTrialsGiveTheSameReport() {
        assertEquals(new Bench(Handlers.sample()).report(), new Bench(Handlers.sample()).report());
    }
}
