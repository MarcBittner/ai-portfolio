package claims.common;

import java.util.Set;

public final class Principal {
    private final String user;
    private final Set<String> groups;

    public Principal(String user, Set<String> groups) {
        this.user = user;
        this.groups = groups;
    }

    public String user() {
        return user;
    }

    public Set<String> groups() {
        return groups;
    }
}
