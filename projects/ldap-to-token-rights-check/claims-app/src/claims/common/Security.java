package claims.common;

import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.HashSet;
import java.util.Hashtable;
import java.util.Map;
import java.util.Set;
import javax.naming.Context;
import javax.naming.NamingEnumeration;
import javax.naming.NamingException;
import javax.naming.directory.DirContext;
import javax.naming.directory.InitialDirContext;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

/** Sign-in and permission against the company directory (LDAP). */
public class Security {
    private final Map<String, Object> config;
    private final Limits limits;

    public Security(Map<String, Object> config, Limits limits) {
        this.config = config;
        this.limits = limits;
    }

    public Principal signIn(String authorization) throws Refused {
        if (authorization == null || !authorization.startsWith("Basic ")) {
            throw new Refused(401, "sign-in refused");
        }
        String pair = new String(Base64.getDecoder().decode(authorization.substring(6)), StandardCharsets.UTF_8);
        int colon = pair.indexOf(':');
        // An empty password would be an anonymous bind, which a directory accepts.
        if (colon < 1 || colon == pair.length() - 1) {
            throw new Refused(401, "sign-in refused");
        }
        String user = pair.substring(0, colon);
        String dn = "uid=" + user.replaceAll("[^A-Za-z0-9.-]", "") + "," + config.get("ldap.people");
        Hashtable<String, String> env = new Hashtable<>();
        env.put(Context.INITIAL_CONTEXT_FACTORY, "com.sun.jndi.ldap.LdapCtxFactory");
        env.put(Context.PROVIDER_URL, (String) config.get("ldap.url"));
        env.put(Context.SECURITY_PRINCIPAL, dn);
        env.put(Context.SECURITY_CREDENTIALS, pair.substring(colon + 1));
        try {
            DirContext directory = new InitialDirContext(env);
            try {
                Set<String> groups = new HashSet<>();
                collectGroups(directory, dn, groups);
                return new Principal(user, groups);
            } finally {
                directory.close();
            }
        } catch (NamingException e) {
            throw new Refused(401, "sign-in refused");
        }
    }

    /** A group can be a member of another group, so follow each one up. */
    private void collectGroups(DirContext directory, String member, Set<String> found) throws NamingException {
        SearchControls scope = new SearchControls();
        NamingEnumeration<SearchResult> hits =
                directory.search((String) config.get("ldap.groups"), "(member={0})", new Object[] {member}, scope);
        while (hits.hasMore()) {
            SearchResult hit = hits.next();
            String name = (String) hit.getAttributes().get("cn").get();
            if (found.add(name)) {
                collectGroups(directory, hit.getNameInNamespace(), found);
            }
        }
    }

    public void requireAny(Principal who, String... groups) throws Refused {
        for (String group : groups) {
            if (who.groups().contains(group)) {
                return;
            }
        }
        throw new Refused(403, "not allowed");
    }

    public BigDecimal paymentLimit(Principal who) {
        return limits.highest(who.groups());
    }

    /** The credential the scheduler hands to the nightly job. */
    public String jobCredential() {
        String pair = config.get("ldap.job.account") + ":" + config.get("ldap.job.password");
        return "Basic " + Base64.getEncoder().encodeToString(pair.getBytes(StandardCharsets.UTF_8));
    }
}
