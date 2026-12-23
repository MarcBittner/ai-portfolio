package desk;

import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

/** Standing misconfigurations, read from the directory alone. */
public final class Posture {
    public record Issue(String identity, String severity, String problem, String fix) {
    }

    private static final String[][] TOXIC = {
            {"Key Custodian", "Audit Log Admin", "can use keys and erase the record of using them"},
            {"Release Builder", "Release Approver", "can build a release and approve it alone"},
    };
    static final int DORMANT_DAYS = 90;

    private Posture() {
    }

    public static List<Issue> check(Collection<Identity> directory) {
        var out = new ArrayList<Issue>();
        for (var i : directory) {
            var privileged = i.roles().stream().filter(Detector::privileged).toList();
            for (var pair : TOXIC) {
                if (i.roles().contains(pair[0]) && i.roles().contains(pair[1])) {
                    out.add(new Issue(i.id(), "High", pair[0] + " plus " + pair[1] + ": " + pair[2] + ".",
                            "Move " + pair[1] + " to a second person."));
                }
            }
            if (privileged.isEmpty()) {
                continue;
            }
            var names = String.join(", ", privileged);
            if (i.kind() == Identity.Kind.AI_AGENT) {
                out.add(new Issue(i.id(), "High", "AI agent holds standing " + names + ".",
                        "Grant for one task and expire it."));
            }
            if (i.kind() == Identity.Kind.PERSON && !i.smartCard()) {
                out.add(new Issue(i.id(), "High", names + " without smart card sign-in.",
                        "Require a smart card before the role applies."));
            }
            if (i.idleDays() > DORMANT_DAYS) {
                out.add(new Issue(i.id(), "Medium", names + " unused for " + i.idleDays() + " days.",
                        "Remove the role."));
            }
        }
        return out;
    }
}
