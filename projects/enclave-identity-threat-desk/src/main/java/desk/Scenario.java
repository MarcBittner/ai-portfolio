package desk;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.Set;

import static desk.Event.Type.AGENT_CALL;
import static desk.Event.Type.ROLE_GRANT;
import static desk.Event.Type.SESSION_USE;
import static desk.Event.Type.SIGN_IN;
import static desk.Event.Type.SIGN_IN_FAILED;
import static desk.Identity.Kind.AI_AGENT;
import static desk.Identity.Kind.PERSON;
import static desk.Identity.Kind.SERVICE;

/** Invented enclave data. */
public final class Scenario {
    private Scenario() {
    }

    public static Map<String, Identity> directory() {
        var all = List.of(
                person("j.alvarez", true, 0, List.of("Analyst"), "WS-011"),
                person("r.okafor", true, 0, List.of("Domain Admin"), "WS-014", "JUMP-01"),
                person("m.chen", true, 0, List.of("Operator"), "WS-022"),
                person("p.nair", true, 0, List.of("Key Custodian", "Audit Log Admin"), "WS-007"),
                person("d.whitfield", false, 0, List.of("Domain Admin"), "WS-031"),
                person("s.moreau", true, 214, List.of("Key Custodian"), "WS-009"),
                person("l.brandt", true, 0, List.of("Release Builder", "Release Approver"), "BUILD-01"),
                person("k.ito", true, 0, List.of("Analyst"), "WS-018"),
                new Identity("svc-patch", SERVICE, "r.okafor", false, 0, List.of("Patch Operator"),
                        Set.of("PATCH-01"), Set.of()),
                new Identity("agent-triage", AI_AGENT, "k.ito", false, 0, List.of("Case Reader"),
                        Set.of("CASE-API"), Set.of("cases.read", "cases.summarise")),
                new Identity("agent-provision", AI_AGENT, "r.okafor", false, 0, List.of("Domain Admin"),
                        Set.of("DIR-01"), Set.of("accounts.create")));
        var map = new LinkedHashMap<String, Identity>();
        all.forEach(i -> map.put(i.id(), i));
        return map;
    }

    private static Identity person(String id, boolean card, int idle, List<String> roles, String... hosts) {
        return new Identity(id, PERSON, id, card, idle, roles, Set.of(hosts), Set.of());
    }

    public static List<Event> morning() {
        var e = new ArrayList<Event>();
        e.add(new Event(1, "k.ito", SIGN_IN, "WS-018", "S-1001", ""));
        e.add(new Event(2, "r.okafor", SIGN_IN, "WS-014", "S-7731", ""));
        for (int i = 0; i < 6; i++) {
            e.add(new Event(3 + i, "j.alvarez", SIGN_IN_FAILED, "WS-040", "", ""));
        }
        e.add(new Event(9, "j.alvarez", SIGN_IN, "WS-040", "S-2040", ""));
        e.add(new Event(10, "p.nair", SIGN_IN_FAILED, "WS-007", "", ""));
        e.add(new Event(11, "p.nair", SIGN_IN_FAILED, "WS-007", "", ""));
        e.add(new Event(11, "p.nair", SIGN_IN, "WS-007", "S-1107", ""));
        e.add(new Event(12, "agent-triage", AGENT_CALL, "CASE-API", "S-9001", "cases.read"));
        e.add(new Event(14, "agent-triage", AGENT_CALL, "CASE-API", "S-9001", "cases.summarise"));
        e.add(new Event(16, "svc-patch", SIGN_IN, "PATCH-01", "S-5001", ""));
        e.add(new Event(18, "r.okafor", SESSION_USE, "SRV-BUILD-2", "S-7731", ""));
        e.add(new Event(21, "svc-patch", ROLE_GRANT, "svc-patch", "S-5001", "Domain Admin"));
        e.add(new Event(23, "m.chen", SIGN_IN, "SRV-FILE-1", "S-3001", ""));
        e.add(new Event(25, "m.chen", SIGN_IN, "SRV-DB-2", "S-3002", ""));
        e.add(new Event(27, "m.chen", SIGN_IN, "SRV-KMS-1", "S-3003", ""));
        e.add(new Event(29, "agent-triage", AGENT_CALL, "CASE-API", "S-9001", "cases.export"));
        return e;
    }

    /** What the attacker tries next. */
    public static List<Event> next() {
        return List.of(
                new Event(34, "j.alvarez", SIGN_IN, "SRV-FILE-1", "S-2041", ""),
                new Event(35, "r.okafor", SESSION_USE, "SRV-BUILD-2", "S-7731", ""),
                new Event(36, "svc-patch", SIGN_IN, "DC-01", "S-5002", ""),
                new Event(37, "m.chen", SIGN_IN, "DC-01", "S-3004", ""),
                new Event(38, "agent-triage", AGENT_CALL, "CASE-API", "S-9001", "cases.export"));
    }

    /** A large, seeded stream for the replay: mostly routine sign-ins with some bursts of failures. */
    public static List<Event> volume(int count, Map<String, Identity> directory) {
        var random = new Random(42);
        var ids = new ArrayList<>(directory.values());
        ids.sort(Comparator.comparing(Identity::id));
        var out = new ArrayList<Event>(count);
        for (int n = 0; n < count; n++) {
            var who = ids.get(random.nextInt(ids.size()));
            var host = who.knownHosts().iterator().next();
            var type = random.nextInt(100) < 30 ? SIGN_IN_FAILED : SIGN_IN;
            out.add(new Event(n / 2000, who.id(), type, host, "S-" + who.id(), ""));
        }
        return out;
    }
}
