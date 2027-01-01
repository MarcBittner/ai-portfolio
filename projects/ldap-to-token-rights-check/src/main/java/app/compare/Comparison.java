package app.compare;

import app.map.CodeMap;
import app.map.MapReader;
import com.nimbusds.jose.jwk.RSAKey;
import com.unboundid.ldap.listener.InMemoryDirectoryServer;
import com.unboundid.ldap.listener.InMemoryDirectoryServerConfig;
import com.unboundid.ldap.listener.InMemoryListenerConfig;
import com.unboundid.ldap.sdk.Entry;
import com.unboundid.ldap.sdk.LDAPException;
import com.unboundid.ldap.sdk.Modification;
import com.unboundid.ldap.sdk.ModificationType;
import com.unboundid.ldap.sdk.SearchScope;
import com.unboundid.ldif.LDIFException;
import com.unboundid.ldif.LDIFReader;
import java.io.IOException;
import java.io.Reader;
import java.math.BigDecimal;
import java.net.InetAddress;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;
import java.util.UUID;
import java.util.function.BiFunction;
import java.util.function.Function;
import java.util.function.Predicate;
import javax.xml.parsers.DocumentBuilderFactory;
import org.h2.tools.RunScript;
import org.w3c.dom.Element;

/** Runs every account through every action and limit on the program as it is and as it would be. */
public final class Comparison implements AutoCloseable {
    public record Answer(String status, String body) {
    }

    public record Cell(String person, String action, String amount, String request, Answer before, Answer after,
            String verdict, String decidedAt) {
    }

    public record TokenCheck(String name, Answer before, Answer after) {
    }

    public record Membership(String group, String through) {
    }

    public record Person(String name, boolean removed, List<Membership> directory, List<String> token) {
    }

    public record Result(List<Cell> cells, List<TokenCheck> tokenChecks, List<Cell> differences, boolean passed,
            List<Person> people) {
    }

    private static final String CLAIM = "CL-1001";

    private final Path config;
    private final CodeMap map;
    private final URLClassLoader before;
    private final URLClassLoader after;
    private final RSAKey key = Issuer.newKey();
    private final RSAKey otherKey = Issuer.newKey();

    public Comparison(Path home, Path jars) throws IOException {
        this.config = home.resolve("claims-app/config");
        this.map = MapReader.read(home);
        this.before = loader(jars.resolve("claims-old.jar"));
        this.after = loader(jars.resolve("claims-new.jar"));
    }

    private static URLClassLoader loader(Path jar) throws IOException {
        if (!Files.exists(jar)) {
            throw new IOException("missing " + jar);
        }
        return new URLClassLoader(new URL[] {jar.toUri().toURL()}, Comparison.class.getClassLoader());
    }

    @Override
    public void close() throws IOException {
        before.close();
        after.close();
    }

    public Result run(String mapping, boolean askIssuer) throws Exception {
        InMemoryDirectoryServerConfig settings = new InMemoryDirectoryServerConfig("dc=claims,dc=example");
        settings.setListenerConfigs(InMemoryListenerConfig.createLDAPConfig(
                "claims", InetAddress.getLoopbackAddress(), 0, null));
        InMemoryDirectoryServer directory = new InMemoryDirectoryServer(settings);
        String url = "jdbc:h2:mem:" + UUID.randomUUID();
        try (Connection db = DriverManager.getConnection(url)) {
            directory.importFromLDIF(true, config.resolve("directory.ldif").toString());
            directory.startListening();
            try (Reader schema = Files.newBufferedReader(config.resolve("schema.sql"))) {
                RunScript.execute(db, schema);
            }
            db.setAutoCommit(false);
            return compare(directory, db, mapping, askIssuer);
        } finally {
            directory.shutDown(true);
        }
    }

    private Result compare(InMemoryDirectoryServer directory, Connection db, String mapping, boolean askIssuer)
            throws Exception {
        Issuer issuer = new Issuer(key, directory, mapping);
        List<Entry> accounts = accounts();
        Map<String, String> tokens = new HashMap<>();
        Map<String, Person> people = new LinkedHashMap<>();
        for (Entry account : accounts) {
            String uid = account.getAttributeValue("uid");
            tokens.put(uid, issuer.token(uid));
            boolean leaves = account.hasAttribute("description");
            List<Membership> groups = issuer.membership(uid).entrySet().stream()
                    .map(e -> new Membership(e.getKey(), e.getValue())).toList();
            people.put(uid, new Person(account.getAttributeValue("cn"), leaves, groups, issuer.tokenGroups(uid)));
        }

        Properties properties = new Properties();
        try (Reader in = Files.newBufferedReader(config.resolve("app.properties"))) {
            properties.load(in);
        }
        Map<String, Object> settings = new HashMap<>();
        properties.forEach((k, v) -> settings.put((String) k, v));
        settings.put("ldap.url", "ldap://127.0.0.1:" + directory.getListenPort());
        settings.put("token.jwks", issuer.keySet());
        settings.put("token.issuer", Issuer.NAME);
        settings.put("token.audience", Issuer.AUDIENCE);
        settings.put("token.active", (Predicate<String>) uid -> !askIssuer || issuer.isActive(uid));
        settings.put("token.client", (Function<String, String>) issuer::token);

        Map<String, BigDecimal> limits = limits();
        BiFunction<Map<String, String>, Connection, Map<String, String>> old = program(before, settings, limits);
        BiFunction<Map<String, String>, Connection, Map<String, String>> upgraded = program(after, settings, limits);

        // Tokens are out; now the account leaves the company.
        for (Entry account : accounts) {
            if (account.hasAttribute("description")) {
                remove(directory, account);
                issuer.remove(account.getAttributeValue("uid"));
            }
        }

        List<String> amounts = limits.values().stream().sorted().distinct()
                .flatMap(l -> java.util.stream.Stream.of(l, l.add(new BigDecimal("0.01"))))
                .map(BigDecimal::toPlainString).toList();
        String jobAccount = (String) settings.get("ldap.job.account");
        List<Cell> cells = new ArrayList<>();
        for (Entry account : accounts) {
            String uid = account.getAttributeValue("uid");
            String password = account.getAttributeValue("userPassword");
            for (CodeMap.Entry action : map.entries()) {
                for (String amount : action.amounts() ? amounts : java.util.Collections.<String>singletonList(null)) {
                    // The job account runs the job the way the scheduler does, with the credential it fetches.
                    boolean scheduled = action.kind().equals("job") && uid.equals(jobAccount);
                    Answer was = ask(old, db, action, amount, scheduled ? null : basic(uid, password));
                    Answer now = ask(upgraded, db, action, amount, scheduled ? null : "Bearer " + tokens.get(uid));
                    String verdict = verdict(was, now);
                    cells.add(new Cell(people.get(uid).name(), action.action(), amount, describe(action, amount), was, now,
                            verdict, decidedAt(action, was, now)));
                }
            }
        }

        List<TokenCheck> checks = tokenChecks(issuer, old, upgraded, db, amounts.get(0));
        List<Cell> differences = cells.stream().filter(c -> !c.verdict().startsWith("same")).toList();
        boolean passed = differences.isEmpty()
                && checks.stream().allMatch(c -> c.after().status().equals("401") && c.after().equals(c.before()));
        return new Result(cells, checks, differences, passed, List.copyOf(people.values()));
    }

    /** Credentials only the new version can be handed; the old side gets a wrong password. */
    private List<TokenCheck> tokenChecks(Issuer issuer, BiFunction<Map<String, String>, Connection, Map<String, String>> old,
            BiFunction<Map<String, String>, Connection, Map<String, String>> upgraded, Connection db, String amount)
            throws SQLException {
        CodeMap.Entry action = map.entries().stream().filter(CodeMap.Entry::amounts).findFirst().orElseThrow();
        String uid = "adjuster";
        Instant later = Instant.now().plusSeconds(600);
        Map<String, String> tokens = new LinkedHashMap<>();
        tokens.put("Expired token", issuer.sign(
                issuer.claims(uid, Issuer.NAME, Issuer.AUDIENCE, Instant.now().minusSeconds(120)), "at+jwt", issuer.key()));
        tokens.put("Token for another system", issuer.sign(
                issuer.claims(uid, Issuer.NAME, "api://payroll", later), "at+jwt", issuer.key()));
        tokens.put("Token from another issuer", issuer.sign(
                issuer.claims(uid, "https://other.example", Issuer.AUDIENCE, later), "at+jwt", issuer.key()));
        tokens.put("Unsigned token", Issuer.unsigned(issuer.claims(uid, Issuer.NAME, Issuer.AUDIENCE, later)));
        tokens.put("Token signed with another key", issuer.sign(
                issuer.claims(uid, Issuer.NAME, Issuer.AUDIENCE, later), "at+jwt", otherKey));
        tokens.put("Token that is not an access token", issuer.sign(
                issuer.claims(uid, Issuer.NAME, Issuer.AUDIENCE, later), "JWT", issuer.key()));
        Answer wrongPassword = ask(old, db, action, amount, basic(uid, "not-the-password"));
        List<TokenCheck> checks = new ArrayList<>();
        for (var token : tokens.entrySet()) {
            checks.add(new TokenCheck(token.getKey(), wrongPassword,
                    ask(upgraded, db, action, amount, "Bearer " + token.getValue())));
        }
        return checks;
    }

    @SuppressWarnings("unchecked")
    private static BiFunction<Map<String, String>, Connection, Map<String, String>> program(
            ClassLoader loader, Map<String, Object> settings, Map<String, BigDecimal> limits)
            throws ReflectiveOperationException {
        return (BiFunction<Map<String, String>, Connection, Map<String, String>>) Class
                .forName("claims.web.Dispatcher", true, loader)
                .getConstructor(Map.class, Map.class).newInstance(settings, limits);
    }

    private static Answer ask(BiFunction<Map<String, String>, Connection, Map<String, String>> program, Connection db,
            CodeMap.Entry action, String amount, String authorization) throws SQLException {
        Map<String, String> request = new HashMap<>();
        request.put("handler", action.handler());
        request.put("id", CLAIM);
        if (amount != null) {
            request.put("amount", amount);
        }
        if (authorization != null) {
            request.put("authorization", authorization);
        }
        try {
            Map<String, String> answer = program.apply(request, db);
            return new Answer(answer.get("status"), answer.get("body"));
        } finally {
            db.rollback();
        }
    }

    private static String verdict(Answer was, Answer now) {
        boolean could = was.status().equals("200");
        boolean can = now.status().equals("200");
        if (was.equals(now)) {
            return could ? "same-allowed" : "same-refused";
        }
        if (could != can) {
            return could ? "loses" : "gains";
        }
        return "changed";
    }

    private String decidedAt(CodeMap.Entry action, Answer was, Answer now) {
        boolean signIn = was.status().equals("401") || now.status().equals("401");
        return map.checks().stream()
                .filter(c -> c.entry().equals(action.handler()) && c.file().equals(action.file())
                        && c.call().equals("signIn") == signIn)
                .reduce((first, second) -> second)
                .map(c -> c.file() + ":" + c.line())
                .orElse(action.file() + ":" + action.line());
    }

    private static String describe(CodeMap.Entry action, String amount) {
        if (action.kind().equals("job")) {
            return "run job " + action.path();
        }
        return action.method() + " " + action.path().replace("{id}", CLAIM) + (amount == null ? "" : " amount=" + amount);
    }

    private static String basic(String uid, String password) {
        return "Basic " + Base64.getEncoder().encodeToString((uid + ":" + password).getBytes(StandardCharsets.UTF_8));
    }

    private List<Entry> accounts() throws IOException, LDIFException {
        List<Entry> accounts = new ArrayList<>();
        try (LDIFReader reader = new LDIFReader(config.resolve("directory.ldif").toFile())) {
            for (Entry entry = reader.readEntry(); entry != null; entry = reader.readEntry()) {
                if (entry.hasAttribute("uid")) {
                    accounts.add(entry);
                }
            }
        }
        return accounts;
    }

    private static void remove(InMemoryDirectoryServer directory, Entry account) throws LDAPException {
        var groups = directory.search("ou=groups,dc=claims,dc=example", SearchScope.SUB, "(member=" + account.getDN() + ")");
        for (var group : groups.getSearchEntries()) {
            directory.modify(group.getDN(), new Modification(ModificationType.DELETE, "member", account.getDN()));
        }
        directory.delete(account.getDN());
    }

    private Map<String, BigDecimal> limits() throws Exception {
        var nodes = DocumentBuilderFactory.newInstance().newDocumentBuilder()
                .parse(config.resolve("limits.xml").toFile()).getElementsByTagName("limit");
        Map<String, BigDecimal> limits = new LinkedHashMap<>();
        for (int i = 0; i < nodes.getLength(); i++) {
            Element limit = (Element) nodes.item(i);
            limits.put(limit.getAttribute("group"), new BigDecimal(limit.getAttribute("amount")));
        }
        return limits;
    }
}
