package mergecheck;

import static mergecheck.Handlers.COUNTER;
import static mergecheck.Handlers.ONE;
import static mergecheck.Handlers.listener;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class InputTest {
    private static String refused(String source, String schema, String events) {
        return assertThrows(Unsupported.class, () -> new Bench(new Bench.Input(source, schema, events)).report()).getMessage();
    }

    private static String body(String code) {
        return listener("@KafkaListener(topics = \"t\") public void on(E e) { " + code + " }");
    }

    @Test
    void sqlThatReachesOutOfTheDatabaseIsRefused() {
        for (String sql : new String[] {
            "CREATE ALIAS x AS 'void x() {}'", "RUNSCRIPT FROM 'http://x'", "CREATE TABLE t AS SELECT * FROM CSVREAD('/etc/passwd')", "CREATE TABLE t (a INT) ENGINE \"x\"",
            "CREATE TRIGGER t BEFORE INSERT ON a CALL 'x'", "CREATE LINKED TABLE t('','','','','')", "DROP TABLE counter", "SET MODE Oracle", "CREATE TABLE t (a VARCHAR DEFAULT FILE_READ('/etc/passwd'))", "CREATE /* */ TABLE t (a INT)",
        }) assertTrue(refused(body(""), sql + ";" + COUNTER, ONE).startsWith("Tables:"), sql);
        for (String sql : new String[] {"SELECT FILE_READ('/etc/passwd')", "CALL 1", "SELECT 1; DROP TABLE counter", "SELECT * FROM INFORMATION_SCHEMA.USERS", "SELECT * FROM SYSTEM_RANGE(1, 1000000000)"})
            assertTrue(refused(body("jdbc.queryForList(\"" + sql + "\");"), COUNTER, ONE).startsWith("Line "), sql);
    }

    @Test
    void javaBeyondTheKnownCallsIsRefusedWithItsLine() {
        assertEquals("Line 6: the bench does not know System.", refused(body("System.exit(1);"), COUNTER, ONE));
        assertEquals("Line 6: the bench does not know Runtime.", refused(body("Runtime.getRuntime().exec(\"ls\");"), COUNTER, ONE));
        assertTrue(refused(body("while (true) { }"), COUNTER, ONE).startsWith("Line 6: the bench does not read this kind of statement"));
        assertTrue(refused(body("e.getClass();"), COUNTER, ONE).startsWith("Line 6: the bench does not know .getClass(...)"));
        assertTrue(refused(body("int x = 1").replace("}\n}", "}"), COUNTER, ONE).startsWith("Line 6: not valid Java"));
        assertTrue(refused(listener("private final OrderRepository orders; @KafkaListener(topics = \"t\") public void on(E e) { orders.save(e); }"), COUNTER, ONE).contains("the bench does not know OrderRepository"));
    }

    @Test
    void aHandlerThatNeverEndsIsStopped() {
        String loop = listener("@KafkaListener(topics = \"t\") public void on(E e) { again(e); } void again(E e) { again(e); }");
        assertTrue(refused(loop, COUNTER, ONE).contains("30 deep"));
        String wide = listener("@KafkaListener(topics = \"t\") public void on(E e) { " + "a(e); a(e);".repeat(1) + " } "
            + "void a(E e) { b(e); b(e); b(e); b(e); b(e); b(e); b(e); b(e); b(e); } void b(E e) { c(e); c(e); c(e); c(e); c(e); c(e); c(e); c(e); c(e); } void c(E e) { d(e); d(e); d(e); d(e); d(e); d(e); d(e); d(e); d(e); } void d(E e) { f(e); f(e); f(e); f(e); f(e); f(e); f(e); } void f(E e) { }");
        assertTrue(refused(wide, COUNTER, ONE).contains("20,000 steps"));
        assertTrue(refused(body("String s = " + "(".repeat(6000) + "1" + ")".repeat(6000) + ";"), COUNTER, ONE).length() > 0);
    }

    @Test
    void tooManyLinesAreRefusedBeforeTheyAreCompared() {
        assertEquals("The handler is longer than 800 lines.", refused(body("\n".repeat(2000)), COUNTER, ONE));
        assertEquals("The tables are longer than 400 lines.", refused(body(""), COUNTER + "\n".repeat(5000), ONE));
    }

    @Test
    void aStatementThatWouldFillTheMemoryIsRefused() {
        for (String from : new String[] {"counter a, counter b", "counter a JOIN counter b ON 1 = 1", "(SELECT a.v FROM counter a, counter b) x"})
            assertEquals("Line 6: the bench does not write rows from two tables at once.", refused(body("jdbc.update(\"INSERT INTO counter SELECT 'x', 1 FROM " + from + "\");"), COUNTER, ONE));
        String log = COUNTER + "; CREATE TABLE log (id BIGINT GENERATED ALWAYS AS IDENTITY, v INT)";
        assertEquals("Line 6: one statement writes more than 200 rows.",
            refused(body("jdbc.update(\"INSERT INTO log (v) SELECT v FROM counter\"); " + "jdbc.update(\"INSERT INTO log (v) SELECT v FROM log\");".repeat(9)), log, ONE));
        assertTrue(new Bench(new Bench.Input(body("jdbc.update(\"INSERT INTO log (v) SELECT v FROM counter c WHERE id IN ('c', 'd') AND NOT EXISTS (SELECT 1 FROM log)\");"), log, ONE)).report().tried() > 0);
    }

    @Test
    void eventsAreReadAsTheyStand() {
        assertEquals("{a=x \"y\", b=-2, c=null}", Events.read("{\"a\": \"x \\\"y\\\"\", \"b\": -2, \"c\": null}").get(0).toString());
        assertTrue(refused(body(""), COUNTER, "").contains("at least one event"));
        assertTrue(refused(body(""), COUNTER, "{\"id\":1").startsWith("Event line 1 is not a flat JSON object"));
        assertEquals("Events: the field n of E is missing.", refused(body(""), COUNTER, "{\"id\":\"1\"}"));
        assertEquals("Events: n is not a number.", refused(body(""), COUNTER, "{\"id\":\"1\",\"n\":\"many\"}"));
    }

    @Test
    void emptyFieldsAreNamed() {
        assertEquals("Paste a handler first.", refused(" ", COUNTER, ONE));
        assertEquals("Add the tables the handler uses.", refused(body(""), "", ONE));
        assertEquals("No method has @KafkaListener.", refused("class A {}", COUNTER, ONE));
    }

    @Test
    void theArithmeticIsJavas() {
        String code = """
            int a = 7 / 2; long b = 3L * a; String s = "n" + a + b;
            BigDecimal d = new BigDecimal("1.10").add(BigDecimal.ONE);
            if (d.compareTo(new BigDecimal("2.1")) == 0 && !s.isEmpty()) { kafka.send("out", s, "%s of %s".formatted(d, e)); }
            """;
        var steps = new Bench(new Bench.Input(body(code), COUNTER, ONE)).replay("plain").steps();
        assertEquals("send out [n39] 2.10 of {\"id\":\"E-1\",\"n\":1}", steps.get(0).what());
    }
}
