package blindspots.server;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class TicketReaderTest {
    private final Samples.Sample sample = new Samples().all().get(0);
    private final TicketReader.Question fifthCall = new TicketReader.Question(sample.ticket(), "if (callsMade > MAX_CALLS) {",
        "if (callsMade >= MAX_CALLS) {", "RetryRule.waitBeforeNextCall(\"GET\", true, 503, 4, 0)",
        Map.of("callsMade", "4", "status", "503"), "returns 500L", "returns -1L");

    private TicketReader.Reading ask(String modelText) {
        return new TicketReader((system, prompt) -> modelText).read(fifthCall);
    }

    @Test
    void withoutAModelTheRulesPointAtTheLineButDoNotDecide() {
        TicketReader.Reading r = new TicketReader(null).read(fifthCall);
        assertThat(r.source()).isEqualTo("rules");
        assertThat(r.side()).isEqualTo("unclear");
        assertThat(r.lines().get(0)).startsWith("1. Make at most 4 calls");
    }

    @Test
    void theRulesFindTheRightLineForEveryChangedCondition() {
        Map<String, String> expected = Map.of(
            "boolean mayHelp = status == TIMEOUT || status == 429 || status == 503;", "2.",
            "if (status == TIMEOUT && method.equals(\"POST\") && !hasKey) {", "3.",
            "if (retryAfterSeconds > 30) {", "5.");
        expected.forEach((line, start) -> assertThat(TicketReader.matching(sample.ticket(), line, Map.of()).get(0)).as(line).startsWith(start));
        assertThat(TicketReader.matching(sample.ticket(), "zebra = 7;", Map.of())).isEmpty();
    }

    @Test
    void aBareZeroOrOneDoesNotPointAtARule() {
        String ticket = new Samples().all().get(1).ticket();
        assertThat(TicketReader.matching(ticket, "long share = total == 0 ? 0 : refund * price / total;", Map.of()).get(0)).startsWith("1.");
        List<String> loop = TicketReader.matching(ticket, "for (int i = 0; i < left; i++) {", Map.of());
        assertThat(loop).hasSize(1);
        assertThat(loop.get(0)).startsWith("2.");
    }

    @Test
    void anAddressThatIsNoAddressLeavesTheRules() {
        for (String url : List.of("not a url", "http://127.0.0.1:1", "ftp://x")) {
            TicketReader.Reading r = new TicketReader(Gateway.at(url, null, null, java.time.Duration.ofSeconds(2))).read(fifthCall);
            assertThat(r.source()).as(url).isEqualTo("rules");
            assertThat(r.note()).contains("did not answer");
        }
    }

    @Test
    void aModelAnswerThatQuotesTheTicketIsUsed() {
        TicketReader.Reading r = ask("```json\n{\"quote\":\"Make at most 4 calls for one payment\",\"side\":\"other\",\"why\":\"After 4 calls no further call is allowed.\"}\n```");
        assertThat(r.source()).isEqualTo("model");
        assertThat(r.side()).isEqualTo("other");
        assertThat(r.lines()).isEqualTo(List.of("1. Make at most 4 calls for one payment, the first call included."));
    }

    @Test
    void inventedQuotesNumbersAndSidesAreRefused() {
        assertThat(ask("{\"quote\":\"Make at most 5 calls\",\"side\":\"code\",\"why\":\"ok\"}").note()).contains("not in the ticket");
        assertThat(ask("{\"quote\":\"Make at most 4 calls\",\"side\":\"code\",\"why\":\"Because 9 calls are fine.\"}").note()).contains("9");
        assertThat(ask("{\"quote\":\"Make at most 4 calls\",\"side\":\"merge\",\"why\":\"ok\"}").source()).isEqualTo("rules");
        assertThat(ask("{\"quote\":\"\",\"side\":\"code\",\"why\":\"ok\"}").source()).isEqualTo("rules");
        assertThat(ask("I think it is fine").source()).isEqualTo("rules");
    }

    @Test
    void aModelThatFailsLeavesTheRules() {
        TicketReader.Reading r = new TicketReader((system, prompt) -> {
            throw new IOException("refused");
        }).read(fifthCall);
        assertThat(r.source()).isEqualTo("rules");
        assertThat(r.note()).contains("did not answer");
        assertThat(r.lines()).isNotEmpty();
    }
}
