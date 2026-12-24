package blindspots.server;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;

class TestWriterTest {
    private static final String TESTS = """
        package shop;

        import static org.junit.jupiter.api.Assertions.assertEquals;

        import org.junit.jupiter.api.Test;

        class PriceTest {
            @Test
            void priceCase1() {
                assertEquals(1, Price.price(1));
            }
        }
        """;

    @Test
    void addsATestWithAFreeNameBeforeTheLastBrace() {
        String after = TestWriter.add(TESTS, "price", "Price.price(4)", "returns", "5L", List.of());
        assertThat(after).endsWith("""

                @Test
                void priceCase2() {
                    assertEquals(5L, Price.price(4));
                }
            }
            """).contains("priceCase1").doesNotContain("import java");
    }

    @Test
    void addsOnlyTheImportsThatAreMissing() {
        String after = TestWriter.add(TESTS, "price", "Price.price(List.of())", "throws", "IllegalStateException",
            List.of("java.util.List"));
        assertThat(after).containsOnlyOnce("import org.junit.jupiter.api.Test;")
            .contains("import static org.junit.jupiter.api.Assertions.assertThrows;", "import java.util.List;",
                "assertThrows(IllegalStateException.class, () -> Price.price(List.of()));");
        String wild = TESTS.replace("Assertions.assertEquals", "Assertions.*").replace("import org", "import java.util.*;\nimport org");
        assertThat(TestWriter.add(wild, "price", "Price.price(List.of())", "throws", "X", List.of("java.util.List")))
            .doesNotContain("import java.util.List;").doesNotContain("Assertions.assertThrows;");
    }

    @Test
    void aMethodWithoutAnAnswerMustNotThrow() {
        assertThat(TestWriter.add(TESTS, "save", "Price.save(4)", "returns", "", List.of()))
            .contains("assertDoesNotThrow(() -> Price.save(4));");
    }
}
