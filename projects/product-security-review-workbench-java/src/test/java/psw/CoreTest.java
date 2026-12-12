package psw;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import org.junit.jupiter.api.Test;
import psw.Model.Finding;
import psw.Model.Report;
import psw.Model.RunIn;
import psw.Model.Waiver;

class CoreTest {
    static final ObjectMapper J = new ObjectMapper();

    static RunIn sample(List<Waiver> waivers) {
        return new RunIn(Api.resource("sarif.json"), Api.resource("sbom.cdx.json"), Api.resource("secrets.json"),
                waivers, "2026-12-11");
    }

    static List<Waiver> sampleWaivers() throws Exception {
        JsonNode w = Api.resource("waivers.json");
        return List.of(J.treeToValue(w.get(0), Waiver.class), J.treeToValue(w.get(1), Waiver.class));
    }

    static Finding find(Report r, String needle) {
        return r.findings().stream().filter(f -> f.key().contains(needle)).findFirst().orElseThrow();
    }

    @Test
    void dedupeMergesSameLocationAcrossAnalyzersAndSecrets() {
        Report r = Triage.run(sample(List.of()));
        assertEquals(17, r.counts().raw());
        assertEquals(14, r.counts().deduped());
        Finding mqtt = find(r, "mqtt_client.cpp");
        assertEquals(List.of("cppcheck-premium", "codeql"), mqtt.tools());
        Finding session = find(r, "session.cpp");
        assertTrue(session.sources().containsAll(List.of("sast", "secrets")));
    }

    @Test
    void vexNotAffectedIsSuppressedNotScored() {
        Report r = Triage.run(sample(List.of()));
        assertEquals(1, r.suppressed().size());
        assertEquals("CVE-2022-37434", r.suppressed().get(0).cve());
        assertTrue(r.findings().stream().noneMatch(f -> "CVE-2022-37434".equals(f.cve())));
    }

    @Test
    void knownExploitedAndVerifiedSecretsBlock() {
        Report r = Triage.run(sample(List.of()));
        assertTrue(find(r, "CVE-2021-44228").blocking());
        assertEquals(10.0, find(r, "CVE-2021-44228").score());
        assertTrue(find(r, "dev.env").blocking());
        assertEquals("FAIL", r.gate().verdict());
    }

    @Test
    void testFixturePathsAreDownweighted() {
        Finding f = find(Triage.run(sample(List.of())), "test_keys.pem");
        assertEquals(3.5, f.score());
        assertEquals("P3", f.tier());
        assertTrue(!f.blocking());
    }

    @Test
    void activeWaiverUnblocksAndExpiredWaiverDoesNot() throws Exception {
        Report r = Triage.run(sample(sampleWaivers()));
        Finding curl = find(r, "libcurl");
        assertTrue(!curl.blocking());
        assertTrue(curl.waiver().startsWith("waived until"));
        Finding ssl = find(r, "openssl");
        assertTrue(ssl.waiver().startsWith("waiver EXPIRED"));
        assertEquals(1, r.gate().waived());
    }

    @Test
    void waiverExpiresOnTheDay() throws Exception {
        RunIn late = new RunIn(sample(List.of()).sarif(), sample(List.of()).sbom(), sample(List.of()).secrets(),
                sampleWaivers(), "2027-02-02");
        assertTrue(find(Triage.run(late), "libcurl").blocking());
    }

    @Test
    void missingSbomFailsTheGate() {
        RunIn in = new RunIn(Api.resource("sarif.json"), null, null, List.of(), "2026-12-11");
        Report r = Triage.run(in);
        assertEquals("FAIL", r.gate().verdict());
        assertTrue(r.gate().reasons().stream().anyMatch(x -> x.contains("no SBOM")));
        assertEquals("gap", r.cra().stream().filter(c -> c.id().equals("II.1")).findFirst().orElseThrow().status());
    }

    @Test
    void craMappingFollowsCwe() {
        Report r = Triage.run(sample(List.of()));
        assertTrue(find(r, "mqtt_client.cpp").cra().containsAll(List.of("I.2(a)", "I.2(k)")));
        assertTrue(find(r, "ota.cpp|CWE-494").cra().contains("II.7"));
        assertTrue(find(r, "session.cpp").cra().contains("I.2(b)"));
        assertTrue(find(r, "CVE-2021-44228").cra().contains("II.2"));
        assertEquals("evidenced", r.cra().stream().filter(c -> c.id().equals("II.1")).findFirst().orElseThrow().status());
    }

    @Test
    void badInputIsRejectedWithAMessage() throws Exception {
        RunIn in = new RunIn(null, J.readTree("{\"bomFormat\":\"SPDX\"}"), null, List.of(), "2026-12-11");
        assertThrows(IllegalArgumentException.class, () -> Triage.run(in));
        RunIn arr = new RunIn(null, null, J.readTree("{}"), List.of(), "2026-12-11");
        assertThrows(IllegalArgumentException.class, () -> Triage.run(arr));
    }

    @Test
    void modelTextMayNotInventFindingsOrCves() {
        Report r = Triage.run(sample(List.of()));
        assertNull(Llm.verify("F-01 and F-02 block the release; CVE-2021-44228 is exploited.", r));
        assertNotNull(Llm.verify("F-99 is critical.", r));
        assertNotNull(Llm.verify("Patch CVE-2030-0001 now.", r));
    }
}
