package desk;

import java.io.IOException;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.apache.commons.csv.CSVFormat;
import org.apache.commons.csv.CSVParser;
import org.apache.commons.csv.CSVRecord;
import org.springframework.core.io.ClassPathResource;

/** A OneRoster 1.1 CSV bulk set (manifest, orgs, users), reduced to the staff accounts. */
record StaffFile(Map<String, Person> staff, int rows) {

    record Person(String id, String given, String family, String email, String role, String schoolId, String school) {
        String name() {
            return given + " " + family;
        }
    }

    private static final Set<String> STAFF_ROLES = Set.of("teacher", "administrator");

    static StaffFile read(String folder) {
        Map<String, String> manifest = new LinkedHashMap<>();
        for (CSVRecord r : csv(folder, "manifest.csv", "propertyName", "value")) {
            manifest.put(r.get("propertyName"), r.get("value"));
        }
        // Absence means "switch off" only in a bulk set, so anything else is refused.
        if (!"1.1".equals(manifest.get("oneroster.version")) || !"bulk".equals(manifest.get("file.users"))
                || !"bulk".equals(manifest.get("file.orgs"))) {
            throw new IllegalStateException("not a OneRoster 1.1 bulk set: " + folder);
        }
        Map<String, String> orgs = new LinkedHashMap<>();
        for (CSVRecord r : csv(folder, "orgs.csv", "sourcedId", "name", "type")) {
            orgs.put(r.get("sourcedId"), r.get("name"));
        }
        Map<String, Person> staff = new LinkedHashMap<>();
        List<CSVRecord> users = csv(folder, "users.csv", "sourcedId", "enabledUser", "orgSourcedIds", "role",
                "username", "givenName", "familyName", "email");
        for (CSVRecord r : users) {
            if (!STAFF_ROLES.contains(r.get("role")) || !"true".equals(r.get("enabledUser"))) {
                continue;
            }
            String org = r.get("orgSourcedIds").split(",")[0];
            if (!orgs.containsKey(org)) {
                throw new IllegalStateException("user " + r.get("sourcedId") + " names a school that is not in orgs.csv");
            }
            Person p = new Person(r.get("sourcedId"), r.get("givenName"), r.get("familyName"), r.get("email"),
                    r.get("role"), org, orgs.get(org));
            if (staff.put(p.id(), p) != null) {
                throw new IllegalStateException("sourcedId twice: " + p.id());
            }
        }
        return new StaffFile(staff, users.size());
    }

    static List<CSVRecord> csv(String folder, String name, String... needed) {
        var res = new ClassPathResource("files/" + (folder.isEmpty() ? "" : folder + "/") + name);
        try (var in = new InputStreamReader(res.getInputStream(), StandardCharsets.UTF_8);
                var parser = CSVParser.parse(in, CSVFormat.RFC4180.builder().setHeader().setSkipHeaderRecord(true).build())) {
            if (!parser.getHeaderNames().containsAll(List.of(needed))) {
                throw new IllegalStateException(name + " lacks a column of " + List.of(needed));
            }
            return parser.getRecords();
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }
}
