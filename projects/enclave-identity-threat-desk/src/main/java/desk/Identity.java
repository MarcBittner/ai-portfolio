package desk;

import java.util.List;
import java.util.Set;

public record Identity(String id, Kind kind, String owner, boolean smartCard, int idleDays,
                       List<String> roles, Set<String> knownHosts, Set<String> delegated) {
    public enum Kind { PERSON, SERVICE, AI_AGENT }
}
