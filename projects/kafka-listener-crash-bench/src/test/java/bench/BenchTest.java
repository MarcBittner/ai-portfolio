package bench;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import bench.Bench.Draft;
import bench.Bench.Group;
import bench.Bench.Report;
import java.io.IOException;
import java.util.List;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

/** Start: 10.00 in the account. Two payments, 20.00 and 5.00. The right end is 35.00, worked out by hand. */
class BenchTest {
    @BeforeAll
    static void role() throws Exception {
        Db.prepare();
    }

    static String file(String name) {
        try (var in = BenchTest.class.getResourceAsStream("/sample/" + name)) {
            return new String(in.readAllBytes(), java.nio.charset.StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    static Draft answer(int n) {
        return new Draft(file("answer" + n + ".java"), file("tables.sql"), file("events.json"), "paymentId");
    }

    static Report check(Draft d) {
        return new Bench(d).run();
    }

    static Group group(Report r, String id) {
        return r.groups().stream().filter(g -> g.id().equals(id)).findFirst().orElseThrow();
    }

    static List<String> failing(Report r) {
        return r.groups().stream().filter(g -> g.failed() > 0).map(Group::id).toList();
    }

    static Draft body(String annotations, String body) {
        String code = "class L { JdbcTemplate jdbc; KafkaTemplate<String,String> kafka;\n@KafkaListener " + annotations
                + "\nvoid on(E e) throws Exception {\n" + body + "\n} }";
        return new Draft(code, file("tables.sql"), file("events.json"), "paymentId");
    }

    @Test
    void theFirstAnswerCreditsARedeliveredPaymentTwice() {
        Report r = check(answer(1));
        assertThat(r.tables()).contains("accounts: id acc-1, balance_cents 3500");
        // 10.00 + 20.00 + 20.00 + 5.00
        assertThat(r.headline()).isEqualTo("accounts acc-1: balance_cents 5500, should be 3500");
        assertThat(failing(r)).containsExactly("again", "crash", "broker", "pair", "twin");
    }

    @Test
    void twoPaymentsAtOnceLoseOneOfThem() {
        var story = group(check(answer(1)), "pair").first();
        // Both read 10.00. The end is 30.00 or 15.00, never 35.00.
        assertThat(story.wrong().getFirst()).matches("accounts acc-1: balance_cents (3000|1500), should be 3500");
    }

    @Test
    void withTheAccountAsKeyTheTwoPaymentsCannotMeet() {
        Draft d = answer(1);
        Report r = check(new Draft(d.code(), d.schema(), d.events(), "accountId"));
        assertThat(group(r, "pair").tried()).isZero();
        assertThat(failing(r)).doesNotContain("pair");
    }

    @Test
    void theSecondAnswerStopsTheRepeatButNotTheCrash() {
        Report r = check(answer(2));
        assertThat(failing(r)).containsExactly("crash", "broker", "database", "twin");
        // Steps: read, credit, send, mark. Dying after credit or after send credits again.
        assertThat(group(r, "crash").failed()).isEqualTo(4);
        assertThat(group(r, "crash").tried()).isEqualTo(8);
    }

    @Test
    void theThirdAnswerLosesTheMessageBecauseTheExceptionIsChecked() {
        Report r = check(answer(3));
        assertThat(failing(r)).containsExactly("broker");
        var story = group(r, "broker").first();
        assertThat(story.wrong()).containsExactly("Never sent: wallet-credits, key acc-1: pay-1 credited");
        assertThat(story.cause()).contains("checked");
    }

    @Test
    void joinOrRollbackForRepairsTheThirdAnswer() {
        Draft d = answer(3);
        assertThat(check(new Draft(d.code().replace(".get()", ".join()"), d.schema(), d.events(), d.key())).ok()).isTrue();
        assertThat(check(new Draft(d.code().replace("@Transactional\n", "@Transactional(rollbackFor = Exception.class)\n"),
                d.schema(), d.events(), d.key())).ok()).isTrue();
    }

    @Test
    void theOutboxAnswerEndsRightInEachStory() {
        Report r = check(answer(4));
        assertThat(r.ok()).as(r.headline()).isTrue();
        assertThat(group(r, "broker").tried()).isZero();
        assertThat(group(r, "twin").tried()).isGreaterThan(10);
    }

    @Test
    void aCaughtErrorLosesThePayment() {
        String body = """
                try {
                    if (jdbc.update("INSERT INTO processed_event VALUES (?) ON CONFLICT DO NOTHING", e.paymentId()) == 0) return;
                    jdbc.update("UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ?", e.amountCents(), e.accountId());
                } catch (Exception x) { log.error("failed", x); }""";
        assertThat(group(check(body("", body)), "database").first().wrong()).contains("accounts acc-1: balance_cents 1500, should be 3500");
        // In a transaction the commit fails on the lost connection, so the message comes again.
        assertThat(check(body("@Transactional", body)).ok()).isTrue();
    }

    @Test
    void aCommitAfterACaughtFailureKeepsNothing() {
        Report r = check(body("@Transactional", """
                jdbc.update("UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ?", e.amountCents(), e.accountId());
                try { jdbc.update("INSERT INTO processed_event VALUES (?)", e.paymentId()); }
                catch (DuplicateKeyException x) { return; }"""));
        // Each repeat credits again, then fails on the key. PostgreSQL turns that commit into a rollback, so the end is right.
        assertThat(r.ok()).as(r.headline()).isTrue();
        Report go = check(body("@Transactional", """
                try { jdbc.update("INSERT INTO processed_event VALUES (?)", e.paymentId()); } catch (DuplicateKeyException x) { }
                jdbc.update("INSERT INTO outbox (topic, message_key, payload) VALUES ('t', 'k', ?)", e.paymentId());"""));
        assertThat(group(go, "again").first().wrong()).contains("A message ends in the dead letter topic");
        assertThat(group(go, "again").first().steps()).anyMatch(s -> s.text().contains("current transaction is aborted"));
    }

    @Test
    void lockingTheRowMakesReadThenWriteSafe() {
        String code = """
                if (jdbc.update("INSERT INTO processed_event VALUES (?) ON CONFLICT DO NOTHING", e.paymentId()) == 0) return;
                long b = jdbc.queryForObject("SELECT balance_cents FROM accounts WHERE id = ?%s", Long.class, e.accountId());
                jdbc.update("UPDATE accounts SET balance_cents = ? WHERE id = ?", b + e.amountCents(), e.accountId());""";
        assertThat(failing(check(body("@Transactional", code.formatted(""))))).containsExactly("pair");
        assertThat(check(body("@Transactional", code.formatted(" FOR UPDATE"))).ok()).isTrue();
    }

    @Test
    void aSecondLockOrderIsADeadlockAndIsRetried() {
        Draft d = body("@Transactional", """
                if (jdbc.update("INSERT INTO processed_event VALUES (?) ON CONFLICT DO NOTHING", e.paymentId()) == 0) return;
                jdbc.update("UPDATE accounts SET balance_cents = balance_cents - 1 WHERE id = ?", e.from());
                jdbc.update("UPDATE accounts SET balance_cents = balance_cents + 1 WHERE id = ?", e.to());""");
        Report r = check(new Draft(d.code(), d.schema() + "INSERT INTO accounts VALUES ('acc-2', 1000);",
                "[{\"paymentId\":\"a\",\"from\":\"acc-1\",\"to\":\"acc-2\"},{\"paymentId\":\"b\",\"from\":\"acc-2\",\"to\":\"acc-1\"}]", "paymentId"));
        assertThat(r.ok()).as(r.headline()).isTrue();
    }

    @Test
    void aNewRandomIdOnEachTryIsNoticed() {
        Report r = check(body("@Transactional", """
                if (jdbc.update("INSERT INTO processed_event VALUES (?) ON CONFLICT DO NOTHING", e.paymentId()) == 0) return;
                kafka.send("out", e.paymentId(), UUID.randomUUID().toString()).join();"""));
        assertThat(failing(r)).containsExactly("crash");
        assertThat(r.headline()).startsWith("Sent 2 times with a new random id");
    }

    @Test
    void transactionalOnAnInnerMethodIsPointedOut() {
        String code = "class L { JdbcTemplate jdbc;\n@KafkaListener void on(E e) { save(e); }\n@Transactional void save(E e) {"
                + "jdbc.update(\"UPDATE accounts SET balance_cents = 1\"); } }";
        assertThat(check(new Draft(code, file("tables.sql"), file("events.json"), "paymentId")).note()).contains("save()").contains("proxy");
    }

    @ParameterizedTest
    @CsvSource(delimiter = '|', textBlock = """
            int x = ;                                        | Line 4: this is not valid Java
            redis.opsForValue();                             | Line 4: this bench does not know
            jdbc.update("UPDATE nowhere SET a = 1");         | Line 4: the database says
            jdbc.update("DROP TABLE accounts");              | takes INSERT, UPDATE or DELETE
            jdbc.queryForList("SELECT 1; SET statement_timeout = 0"); | one statement
            jdbc.queryForList("SELECT pg_read_file('/etc/passwd')"); | not allowed
            jdbc.queryForList("SELECT * FROM generate_series(1, 9999999)"); | not allowed
            while (true) { }                                 | steps
            on(e);                                           | too many method calls
            e.nope();                                        | no field “nope”
            y = 1;                                           | only local variables
            """)
    void whatTheBenchCannotRunIsSaidWithTheLine(String body, String says) {
        assertThatThrownBy(() -> check(body("", body))).isInstanceOf(BadInput.class).hasMessageContaining(says);
    }

    @ParameterizedTest
    @ValueSource(strings = {"", "CREATE FUNCTION f() RETURNS int LANGUAGE sql", "DROP ALL OBJECTS", "CREATE TABLE t (a INT", "COPY accounts FROM PROGRAM 'id'",
        "CREATE TABLE t AS SELECT * FROM generate_series(1, 100000000)"})
    void tablesAreOnlyTables(String schema) {
        Draft d = answer(1);
        assertThatThrownBy(() -> check(new Draft(d.code(), schema, d.events(), d.key()))).isInstanceOf(BadInput.class).hasMessageStartingWith("Tables:");
    }

    @ParameterizedTest
    @ValueSource(strings = {"", "{}", "[]", "[1]", "[{\"a\":1},{\"b\":1}]", "[{\"a\":[1]}]", "nonsense", "null"})
    void messagesHaveToBeAListOfFlatObjects(String events) {
        Draft d = answer(1);
        assertThatThrownBy(() -> check(new Draft(d.code(), d.schema(), events, "a"))).isInstanceOf(BadInput.class).hasMessageStartingWith("Messages:");
    }

    @Test
    void aListenerThatFailsOnPlainDeliveryIsAnOrdinaryBug() {
        Report r = check(body("", "throw new IllegalStateException(\"no\");"));
        assertThat(r.ok()).isFalse();
        assertThat(r.groups()).hasSize(1);
        assertThat(r.groups().getFirst().first().steps()).anyMatch(s -> s.kind().equals("parked"));
    }

    @Test
    void aDeadConsumerRunsNoFinallyBlock() {
        Report r = check(body("", """
                try { jdbc.queryForList("SELECT 1"); }
                finally { jdbc.update("INSERT INTO processed_event VALUES (?) ON CONFLICT DO NOTHING", e.paymentId()); }"""));
        assertThat(r.ok()).as(r.headline()).isTrue();
        var steps = check(body("", """
                try { jdbc.update("UPDATE accounts SET balance_cents = balance_cents + 1"); }
                finally { jdbc.update("INSERT INTO processed_event VALUES (?) ON CONFLICT DO NOTHING", e.paymentId()); }"""));
        var died = group(steps, "crash").first().steps();
        int crash = died.stream().map(Delivery.Step::kind).toList().indexOf("crash");
        assertThat(died.get(crash - 1).text()).startsWith("UPDATE accounts");
    }

    @Test
    void aCallbackThatOnlyLogsLosesTheMessage() {
        String code = """
                if (jdbc.update("INSERT INTO processed_event VALUES (?) ON CONFLICT DO NOTHING", e.paymentId()) == 0) return;
                kafka.send("out", e.paymentId(), "done").whenComplete((result, ex) -> { if (ex != null) { log.error("failed", ex); } });""";
        Report r = check(body("@Transactional", code));
        assertThat(failing(r)).containsExactly("broker");
        assertThat(r.headline()).startsWith("Never sent");
    }

    @ParameterizedTest
    @ValueSource(strings = {
        "java.math.BigDecimal x = BigDecimal.valueOf(9); for (int i = 0; i < 400; i++) { x = x.multiply(x); }",
        "String s = \"a\"; for (int i = 0; i < 400; i++) { s = s + s; }",
        "\"a\".startsWith();", "\"a\".longValue();", "Math.max(1);", "Math.max(\"a\", 2);", "BigDecimal x = new BigDecimal(\"a\");",
        "jdbc.update();", "jdbc.update(e.paymentId());", "kafka.send(\"a\");", "List.of(null);", "Long.valueOf();",
        "String s = \"%99999999d\".formatted(1);", "break;", "jdbc.queryForList(\"SELECT ?\", String.class);"})
    void oddCallsAreSaidInWordsAndNeverEndRaw(String odd) {
        try {
            check(body("", odd));
        } catch (BadInput x) {
            assertThat(x.getMessage()).startsWith("Line ");
        }
    }

    @Test
    void cleaningUpLeavesARunningCheckAlone() throws Exception {
        try (Db db = new Db(file("tables.sql"))) {
            Db.clean();
            assertThat(db.snapshot().get("accounts")).containsExactly("id acc-1, balance_cents 1000");
        }
    }

    private static final String WAITS = """
            if (jdbc.update("INSERT INTO processed_event VALUES (?) ON CONFLICT DO NOTHING", e.paymentId()) == 0) return;
            kafka.send("out", e.paymentId(), "done").get();""";

    @ParameterizedTest
    @CsvSource(delimiter = '|', textBlock = """
            rollbackFor = ExecutionException.class                                | true
            rollbackFor = {InterruptedException.class, ExecutionException.class}  | true
            rollbackFor = java.lang.Exception.class                               | true
            propagation = Propagation.REQUIRED, rollbackFor = Throwable.class     | true
            rollbackFor = IOException.class                                       | false
            timeout = 5                                                           | false
            """)
    void rollbackForCountsForTheClassesItNames(String options, boolean right) {
        assertThat(check(body("@Transactional(" + options + ")", WAITS)).ok()).isEqualTo(right);
    }

    @ParameterizedTest
    @CsvSource(delimiter = '|', textBlock = """
            @Transactional(propagation = Propagation.NOT_SUPPORTED) | propagation
            @Transactional(noRollbackFor = Exception.class)         | noRollbackFor
            @Transactional(isolation = Isolation.SERIALIZABLE)      | isolation
            @Transactional("kafkaTransactionManager")               | transaction manager
            @Async                                                  | @Async
            @Transactional private                                  | private
            """)
    void whatWouldChangeTheVerdictIsRefusedAndNotSkipped(String before, String says) {
        assertThatThrownBy(() -> check(body(before, WAITS))).isInstanceOf(BadInput.class).hasMessageStartingWith("Line ").hasMessageContaining(says);
    }

    @Test
    void aSecondListenerIsNotLeftOutInSilence() {
        Draft d = body("", WAITS);
        String two = d.code().substring(0, d.code().lastIndexOf('}')) + "\n@KafkaListener void two(E e) { } }";
        assertThatThrownBy(() -> check(new Draft(two, d.schema(), d.events(), d.key()))).isInstanceOf(BadInput.class).hasMessageContaining("one listener");
    }

    @ParameterizedTest
    @ValueSource(strings = {"OffsetDateTime.now()", "LocalDateTime.now()", "Timestamp.from(Instant.now())"})
    void theTimeCanBeWrittenToAColumnThatNeedsOne(String now) {
        Draft d = body("@Transactional", WAITS.replace(".get()", ".join()") + "\njdbc.update(\"INSERT INTO audit VALUES (?, ?)\", e.paymentId(), " + now + ");");
        Report r = check(new Draft(d.code(), d.schema() + "CREATE TABLE audit (id VARCHAR(20) PRIMARY KEY, at TIMESTAMPTZ NOT NULL);", d.events(), d.key()));
        assertThat(r.ok()).as(r.headline()).isTrue();
    }

    private static String cause(Report r, String id) {
        return group(r, id).first().cause();
    }

    private static final String MARK = "if (jdbc.update(\"INSERT INTO processed_event VALUES (?) ON CONFLICT DO NOTHING\", e.paymentId()) == 0) return;\n";
    private static final String CREDIT = "jdbc.update(\"UPDATE accounts SET balance_cents = balance_cents + ? WHERE id = ?\", e.amountCents(), e.accountId());\n";

    @Test
    void theReasonFitsTheStoryThatIsShown() {
        // Here the second consumer starts when the first has finished.
        assertThat(cause(check(answer(1)), "twin")).startsWith("Nothing in the listener notices");
        assertThat(cause(check(answer(2)), "twin")).contains("looks before");
        assertThat(cause(check(answer(1)), "pair")).contains("read the old value");
        // Saved, but not told to Kafka: the work is done again, not skipped.
        assertThat(cause(check(body("@Transactional", CREDIT)), "crash")).contains("handled again");
        assertThat(cause(check(body("@Transactional", MARK + CREDIT + "kafka.send(\"out\", UUID.randomUUID().toString()).join();")), "crash"))
                .contains("new id").doesNotContain("committed");
        // join() did throw. The mark was saved before it, so the retry skips the send.
        assertThat(cause(check(body("", MARK + "kafka.send(\"out\", \"x\").join();")), "broker")).contains("takes the message for handled");
        assertThat(cause(check(body("", MARK + "try { kafka.send(\"out\", \"x\").join(); } catch (Exception x) { }")), "broker")).contains("caught");
    }

    @ParameterizedTest
    @ValueSource(strings = {"\"x\"", "UUID.randomUUID().toString()"})
    void aLostMessageIsNoticedWhenAnotherOneLooksTheSame(String value) {
        Report r = check(body("", MARK + "kafka.send(\"out\", " + value + ");"));
        assertThat(group(r, "broker").failed()).isEqualTo(2);
        assertThat(group(r, "broker").first().wrong().getFirst()).startsWith("Never sent").endsWith("(1 of 2 went out)");
    }
}
