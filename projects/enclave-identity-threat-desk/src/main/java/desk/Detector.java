package desk;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** Detection state for one identity. Not thread safe: one lane owns an identity at a time. */
final class Detector {
    private static final Set<String> PRIVILEGED = Set.of("Domain Admin", "Key Custodian", "Audit Log Admin");

    private final Identity identity;
    private final Rules rules;
    private final Deque<Integer> failures = new ArrayDeque<>();
    private final Deque<Event> newHostSignIns = new ArrayDeque<>();
    private final Map<String, String> sessionHosts = new HashMap<>();
    private final Set<Finding.Type> raised = new HashSet<>();

    Detector(Identity identity, Rules rules) {
        this.identity = identity;
        this.rules = rules;
    }

    static boolean privileged(String role) {
        return PRIVILEGED.contains(role);
    }

    List<Finding> accept(Event e) {
        var out = new ArrayList<Finding>(1);
        switch (e.type()) {
            case SIGN_IN_FAILED -> {
                expireFailures(e.minute());
                failures.add(e.minute());
            }
            case SIGN_IN -> signIn(e, out);
            case SESSION_USE -> {
                var origin = sessionHosts.putIfAbsent(e.session(), e.host());
                if (origin != null && !origin.equals(e.host())) {
                    raise(out, Finding.Type.SESSION_REUSE, e,
                            "Session " + e.session() + " was opened on " + origin + " and is now used from " + e.host() + ".");
                }
            }
            case ROLE_GRANT -> {
                // For a grant, host names the account that made it.
                if (privileged(e.subject()) && identity.id().equals(e.host())) {
                    raise(out, Finding.Type.PRIVILEGE_ESCALATION, e,
                            identity.id() + " granted itself " + e.subject() + " with no second approver.");
                }
            }
            case AGENT_CALL -> {
                if (identity.kind() == Identity.Kind.AI_AGENT && !identity.delegated().contains(e.subject())) {
                    raise(out, Finding.Type.AGENT_OUT_OF_SCOPE, e,
                            "Called " + e.subject() + " on " + e.host() + ". " + identity.owner()
                                    + " delegated only " + String.join(", ", identity.delegated().stream().sorted().toList()) + ".");
                }
            }
        }
        return out;
    }

    private void signIn(Event e, List<Finding> out) {
        expireFailures(e.minute());
        if (failures.size() >= rules.failuresBeforeSuccess()) {
            raise(out, Finding.Type.CREDENTIAL_GUESSING, e,
                    failures.size() + " failed sign-ins in " + Rules.WINDOW_MINUTES + " minutes, then success on " + e.host() + ".");
        }
        failures.clear();
        sessionHosts.putIfAbsent(e.session(), e.host());
        if (identity.knownHosts().contains(e.host())) {
            return;
        }
        newHostSignIns.removeIf(p -> e.minute() - p.minute() > Rules.WINDOW_MINUTES || p.host().equals(e.host()));
        newHostSignIns.add(e);
        if (newHostSignIns.size() >= rules.newHostsInWindow()) {
            raise(out, Finding.Type.LATERAL_MOVEMENT, e,
                    "Signed in to " + newHostSignIns.size() + " hosts it has never used within " + Rules.WINDOW_MINUTES
                            + " minutes: " + String.join(", ", newHostSignIns.stream().map(Event::host).toList()) + ".");
        }
    }

    private void expireFailures(int now) {
        while (!failures.isEmpty() && now - failures.peek() > Rules.WINDOW_MINUTES) {
            failures.poll();
        }
    }

    private void raise(List<Finding> out, Finding.Type type, Event e, String evidence) {
        if (raised.add(type)) {
            out.add(new Finding(identity.id(), type, e.minute(), evidence));
        }
    }
}
