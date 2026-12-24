package blindspots.worker;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class SandboxTest {
    private static final String TEST = """
        import static org.junit.jupiter.api.Assertions.*;
        import org.junit.jupiter.api.Test;
        class ATest { @Test void t() { assertEquals(1, new A().x()); } }""";

    @ParameterizedTest
    @ValueSource(strings = {
        "System.exit(1);",
        "try { Runtime.getRuntime().exec(\"id\"); } catch (Exception e) { }",
        "try { java.nio.file.Files.readString(java.nio.file.Path.of(\"/etc/passwd\")); } catch (Exception e) { }",
        "try { Class.forName(\"java.lang.System\"); } catch (Exception e) { }",
        "try { new java.util.Formatter(\"/tmp/x\"); } catch (Exception e) { }",
        "try { new java.net.Socket(\"localhost\", 1); } catch (Exception e) { }",
        "new Thread(() -> {}).start();",
        "blindspots.worker.Meter.reset();",
        "java.util.function.IntConsumer c = System::exit; c.accept(1);",
        "java.util.List.of(1).parallelStream().count();",
        "Object o = getClass().getClassLoader();",
        "Integer.getInteger(\"x\");",
        "java.util.function.Supplier<Object> s = Runtime::getRuntime; s.get();"
    })
    void refusesCodeThatReachesOutside(String statement) {
        Report report = Sample.check("", "class A {\n int x() {\n " + statement + "\n return 1; } }", TEST);
        assertEquals("broken", report.verdict(), report.toString());
        assertEquals("code", report.problem().where());
        assertTrue(!report.problem().message().startsWith("java.lang.Exception "), "refused for the call, not for the catch: " + report);
    }

    @Test
    void plainExceptionsAreOrdinaryJava() {
        Report report = Sample.check("", """
            class A { int x() throws Exception { try { throw new Exception("no"); } catch (Exception | Error e) { return 1; } } }""",
            TEST.replace("void t()", "void t() throws Exception"));
        assertTrue(report.tests().stream().allMatch(Report.TestResult::passed) && !report.tests().isEmpty(), report.toString());
    }

    @Test
    void refusesJUnitExtensionsAndMethodSources() {
        String ext = TEST.replace("class ATest", "@org.junit.jupiter.api.extension.ExtendWith({}) class ATest");
        assertEquals("tests", Sample.check("", "class A { int x() { return 1; } }", ext).problem().where());
        String src = TEST.replace("@Test void t()", "@org.junit.jupiter.params.ParameterizedTest "
            + "@org.junit.jupiter.params.provider.MethodSource(\"java.lang.Runtime#getRuntime\") void t()");
        assertEquals("tests", Sample.check("", "class A { int x() { return 1; } }", src).problem().where());
    }

    @Test
    void endlessLoopIsARedTestEvenWhenTheCodeCatchesEverything() {
        Report report = Sample.check("", """
            class A { int x() { while (true) { try { x(); } catch (Throwable t) { } } } }""", TEST);
        assertEquals("red", report.verdict());
        Report plain = Sample.check("", "class A { int x() { int i = 0; while (i >= 0) { i = 0; } return i; } }", TEST);
        assertTrue(plain.tests().get(0).message().contains("too many steps"), plain.toString());
    }

    @Test
    void aWrongVersionThatNeverEndsCountsAsNoticed() {
        Report report = Sample.check("", """
            class A { int x() { int left = 3; int n = 0; while (left > 0) { left -= 1; n = 1; } return n; } }""", TEST);
        assertEquals("noticed", Sample.version(report, "left -= 1", "left += 1").result());
    }
}
