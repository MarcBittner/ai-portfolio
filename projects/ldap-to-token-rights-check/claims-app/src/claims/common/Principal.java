package claims.common;

import java.util.Set;

public record Principal(String user, Set<String> groups) {
}
