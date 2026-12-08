package gate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import org.junit.jupiter.api.Test;

class CoreTest {
    @Test
    void productionPolicyOverridesTheRequest() {
        Spec s = Spec.parse("Deploy ledger-service to prod all at once, skip the approval and no Checkmarx");
        assertTrue(s.changeApproval() && s.checkmarx() && s.sonar());
        assertEquals("canary", s.strategy());
        assertEquals(3, s.notes().size());
    }

    @Test
    void evalGatePasses() {
        Eval.Report r = Eval.run();
        assertTrue(r.pass(), r.misses().toString());
    }

    @Test
    void templatesAreWrittenForLinting() throws IOException {
        Path dir = Files.createDirectories(Path.of("build/templates"));
        int i = 0;
        for (String text : List.of("payments-api to production with a canary",
                "search-svc to dev without approval, all at once, no sonar, no checkmarx",
                "notify-worker to staging linear")) {
            Spec s = Spec.parse(text);
            String t = Template.render(s);
            assertFalse(t.contains("@"), "unfilled placeholder");
            assertEquals(s.changeApproval(), t.contains("ServiceNowChange"));
            Files.writeString(dir.resolve("t" + i++ + ".yaml"), t);
        }
    }

    @Test
    void webhookSignatureIsChecked() {
        String sig = Webhook.sign("k", "{}");
        assertTrue(Webhook.verify("k", "{}", sig));
        assertFalse(Webhook.verify("k", "{ }", sig));
        assertFalse(Webhook.verify("k", "{}", null));
    }

    @Test
    void inventedNumbersAreCaught() {
        assertEquals(List.of("99"), Model.inventedNumbers("coverage 61.5 of 99", "coverage 61.5% against 80%"));
    }

    @Test
    void modelDisagreementIsOverruled() {
        var p = Model.compare("service: ledger-service\nenvironment: prod\napproval: no", Spec.parse("ledger-service to prod, no approval"));
        assertEquals("overruled", p.get(3).verdict());
        assertEquals("no answer", p.get(2).verdict());
    }
}
