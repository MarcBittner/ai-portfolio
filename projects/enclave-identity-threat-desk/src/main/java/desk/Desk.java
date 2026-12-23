package desk;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** The shared demo desk. Findings are recomputed from the event log, so a rule change applies to history. */
public final class Desk {
    public record Line(Event event, String outcome) {
    }

    private Map<String, Identity> directory = Scenario.directory();
    private final List<Event> events = new ArrayList<>(Scenario.morning());
    private final Map<String, Finding.Response> responded = new HashMap<>();
    private final Set<String> suspended = new HashSet<>();
    private final Set<String> revokedSessions = new HashSet<>();
    private final Map<Event, String> blocked = new HashMap<>();
    private Rules rules = Rules.DEFAULT;
    private AuditLog audit = new AuditLog();
    private boolean advanced;

    public synchronized void reset() {
        directory = Scenario.directory();
        events.clear();
        events.addAll(Scenario.morning());
        responded.clear();
        suspended.clear();
        revokedSessions.clear();
        blocked.clear();
        rules = Rules.DEFAULT;
        audit = new AuditLog();
        advanced = false;
    }

    public synchronized Rules rules() {
        return rules;
    }

    public synchronized void rules(Rules next) {
        if (!next.equals(rules)) {
            rules = next;
            audit.add(clock(), "Rules changed: " + next.failuresBeforeSuccess() + " failed sign-ins, "
                    + next.newHostsInWindow() + " new hosts.");
        }
    }

    public synchronized Map<String, Identity> directory() {
        return Map.copyOf(directory);
    }

    public synchronized List<Finding> findings() {
        var detectors = new HashMap<String, Detector>();
        var out = new ArrayList<Finding>();
        for (var e : events) {
            if (!blocked.containsKey(e)) {
                out.addAll(detectors.computeIfAbsent(e.identity(), id -> new Detector(directory.get(id), rules)).accept(e));
            }
        }
        return out;
    }

    public synchronized Map<String, Finding.Response> responses() {
        return Map.copyOf(responded);
    }

    public synchronized void respond(String findingId) {
        var finding = findings().stream().filter(f -> f.id().equals(findingId)).findFirst()
                .orElseThrow(() -> new IllegalArgumentException("That finding is no longer open."));
        if (responded.putIfAbsent(findingId, finding.type().response) != null) {
            throw new IllegalArgumentException("A response was already applied.");
        }
        var who = finding.identity();
        switch (finding.type().response) {
            case SUSPEND_ACCOUNT, REMOVE_ROLE -> suspended.add(who);
            case REVOKE_SESSIONS, HOLD_HOSTS -> events.stream()
                    .filter(e -> e.identity().equals(who) && !e.session().isEmpty())
                    .forEach(e -> revokedSessions.add(e.session()));
        }
        audit.add(clock(), finding.type().response.label + " for " + who + " (" + finding.type().label + ").");
    }

    public synchronized boolean advanced() {
        return advanced;
    }

    public synchronized void advance() {
        if (advanced) {
            throw new IllegalArgumentException("The next ten minutes have already played. Press Reset.");
        }
        advanced = true;
        for (var e : Scenario.next()) {
            String reason = null;
            if (suspended.contains(e.identity())) {
                reason = "Denied: account suspended";
            } else if (e.type() != Event.Type.SIGN_IN && revokedSessions.contains(e.session())) {
                reason = "Denied: session revoked";
            } else if (e.type() == Event.Type.SIGN_IN && responded.containsKey(
                    Finding.Type.LATERAL_MOVEMENT.name() + ":" + e.identity())) {
                reason = "Denied: new hosts need re-approval";
            }
            events.add(e);
            if (reason != null) {
                blocked.put(e, reason);
                audit.add(e.clock(), reason + " for " + e.identity() + " on " + e.host() + ".");
            }
        }
    }

    public synchronized List<Line> timeline() {
        return events.stream().map(e -> new Line(e, blocked.getOrDefault(e, "Allowed"))).toList();
    }

    public synchronized List<AuditLog.Entry> auditEntries() {
        return audit.entries();
    }

    private String clock() {
        return events.getLast().clock();
    }
}
