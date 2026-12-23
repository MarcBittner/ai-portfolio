package desk;

import org.junit.jupiter.api.Test;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DeskTest {
    private static List<String> ids(List<Finding> findings) {
        return findings.stream().map(Finding::id).sorted().toList();
    }

    @Test
    void theMorningRaisesExactlyTheFiveAttacks() {
        assertEquals(List.of(
                "AGENT_OUT_OF_SCOPE:agent-triage", "CREDENTIAL_GUESSING:j.alvarez", "LATERAL_MOVEMENT:m.chen",
                "PRIVILEGE_ESCALATION:svc-patch", "SESSION_REUSE:r.okafor"), ids(new Desk().findings()));
    }

    @Test
    void ruleThresholdsReapplyToHistory() {
        var desk = new Desk();
        desk.rules(new Rules(7, 4));
        assertEquals(List.of("AGENT_OUT_OF_SCOPE:agent-triage", "PRIVILEGE_ESCALATION:svc-patch",
                "SESSION_REUSE:r.okafor"), ids(desk.findings()));
        assertThrows(IllegalArgumentException.class, () -> new Rules(1, 3));
    }

    @Test
    void responsesDenyTheNextSteps() {
        var desk = new Desk();
        desk.findings().forEach(f -> desk.respond(f.id()));
        desk.advance();
        assertEquals(5, desk.timeline().stream().filter(l -> l.outcome().startsWith("Denied")).count());
        assertThrows(IllegalArgumentException.class, desk::advance);
    }

    @Test
    void withoutAResponseTheAttackerGetsThrough() {
        var desk = new Desk();
        desk.respond("SESSION_REUSE:r.okafor");
        desk.advance();
        var denied = desk.timeline().stream().filter(l -> l.outcome().startsWith("Denied"))
                .map(l -> l.event().identity()).toList();
        assertEquals(List.of("r.okafor"), denied);
        assertThrows(IllegalArgumentException.class, () -> desk.respond("SESSION_REUSE:r.okafor"));
    }

    @Test
    void parallelLanesMatchOneThread() {
        var directory = Scenario.directory();
        var events = Scenario.volume(20_000, directory);
        var one = Pipeline.run(events, directory, Rules.DEFAULT, 1);
        assertFalse(one.isEmpty());
        assertEquals(one, Pipeline.run(events, directory, Rules.DEFAULT, 8));
    }

    @Test
    void postureFindsToxicPairsAndWeakAdmins() {
        var who = Posture.check(Scenario.directory().values()).stream().map(Posture.Issue::identity).toList();
        assertEquals(List.of("p.nair", "d.whitfield", "s.moreau", "l.brandt", "agent-provision"), who);
    }

    @Test
    void anEditedOrRemovedAuditEntryBreaksTheChain() {
        var log = new AuditLog();
        log.add("09:00", "one");
        log.add("09:01", "two");
        log.add("09:02", "three");
        var chain = new ArrayList<>(log.entries());
        assertEquals(0, AuditLog.firstBroken(chain));
        chain.remove(1);
        assertEquals(2, AuditLog.firstBroken(chain));
    }

    @Test
    void httpServesPageStateAndErrors() throws Exception {
        var server = new Server().start(0);
        try (var client = HttpClient.newHttpClient()) {
            var base = "http://localhost:" + server.getAddress().getPort();
            var get = HttpResponse.BodyHandlers.ofString();
            for (var path : List.of("/", "/app.js", "/style.css", "/health", "/api/state")) {
                assertEquals(200, client.send(HttpRequest.newBuilder(URI.create(base + path)).build(), get).statusCode(), path);
            }
            var bad = client.send(HttpRequest.newBuilder(URI.create(base + "/api/respond?finding=nope"))
                    .POST(HttpRequest.BodyPublishers.noBody()).build(), get);
            assertEquals(409, bad.statusCode());
            assertTrue(bad.body().contains("no longer open"));
        } finally {
            server.stop(0);
        }
    }
}
