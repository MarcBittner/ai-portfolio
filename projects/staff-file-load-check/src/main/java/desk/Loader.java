package desk;

import desk.StaffFile.Person;
import java.sql.Date;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Collectors;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
class Loader {

    static final List<String> FILES = List.of("normal", "school-missing", "ids-changed", "school-missing-corrected",
            "ids-changed-corrected");
    static final int MAX_SANDBOXES = 300;

    record Change(String name, String school, String what) {}

    record Gap(String form, String due, String teacher, String evaluator, boolean teacherLost, boolean evaluatorLost) {}

    record Result(String file, int limit, boolean stopped, int rowsInFile, int accountsNow,
            int teachersNew, int teachersChanged, int teachersOff, int adminsNew, int adminsChanged, int adminsOff,
            int accountsOff, List<String> reasons, List<Change> off, List<Change> changed, List<Change> added,
            List<Gap> gaps, int evaluationsOpen) {}

    private record Diff(Result result, List<Person> upsert, List<String> switchOff) {}

    private final JdbcTemplate db;
    private final StaffFile baseline = StaffFile.read("baseline");

    Loader(JdbcTemplate db) {
        this.db = db;
    }

    /** HR's corrected export is the complete, unbroken one. */
    static StaffFile file(String name) {
        if (!FILES.contains(name)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "No such file. Pick one of the files on the page.");
        }
        return StaffFile.read(name.endsWith("-corrected") ? "normal" : name);
    }

    @Transactional
    String create() {
        // Oldest visitors make room; their rows go with them (ON DELETE CASCADE).
        Integer n = db.queryForObject("SELECT COUNT(*) FROM sandbox", Integer.class);
        if (n != null && n >= MAX_SANDBOXES) {
            db.update("DELETE FROM sandbox ORDER BY created LIMIT ?", n - MAX_SANDBOXES + 1);
        }
        String id = UUID.randomUUID().toString();
        db.update("INSERT INTO sandbox (id) VALUES (?)", id);
        seed(id);
        return id;
    }

    @Transactional
    void reset(String sandbox) {
        lock(sandbox);
        db.update("DELETE FROM evaluation WHERE sandbox = ?", sandbox);
        db.update("DELETE FROM staff WHERE sandbox = ?", sandbox);
        seed(sandbox);
    }

    private void seed(String id) {
        upsert(id, List.copyOf(baseline.staff().values()));
        List<Object[]> rows = new ArrayList<>();
        int i = 0;
        for (var r : StaffFile.csv("", "evaluations.csv", "teacher", "evaluator", "form", "due")) {
            rows.add(new Object[] {id, ++i, r.get("teacher"), r.get("evaluator"), r.get("form"), Date.valueOf(r.get("due"))});
        }
        db.batchUpdate("INSERT INTO evaluation (sandbox, id, teacher_id, evaluator_id, form, due) VALUES (?,?,?,?,?,?)", rows);
    }

    private void upsert(String id, List<Person> people) {
        db.batchUpdate("""
                INSERT INTO staff (sandbox, sourced_id, given_name, family_name, email, role, school_id, school_name, active)
                VALUES (?,?,?,?,?,?,?,?,TRUE) AS f
                ON DUPLICATE KEY UPDATE given_name = f.given_name, family_name = f.family_name, email = f.email,
                  role = f.role, school_id = f.school_id, school_name = f.school_name, active = TRUE
                """, people.stream().map(p -> new Object[] {id, p.id(), p.given(), p.family(), p.email(), p.role(),
                        p.schoolId(), p.school()}).toList());
    }

    private void lock(String sandbox) {
        if (db.queryForList("SELECT id FROM sandbox WHERE id = ? FOR UPDATE", sandbox).isEmpty()) {
            throw gone();
        }
    }

    private static ResponseStatusException gone() {
        return new ResponseStatusException(HttpStatus.NOT_FOUND, "This copy of the district has expired. Press Start over.");
    }

    @Transactional(readOnly = true)
    Result preview(String sandbox, String file, int limit) {
        if (db.queryForList("SELECT id FROM sandbox WHERE id = ?", sandbox).isEmpty()) {
            throw gone();
        }
        return compare(sandbox, file, limit).result();
    }

    /** One transaction: the file is compared again here, under a row lock, and a stopped file writes nothing. */
    @Transactional
    Result load(String sandbox, String file, int limit) {
        lock(sandbox);
        Diff d = compare(sandbox, file, limit);
        if (d.result().stopped()) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Refused by the server: " + d.result().accountsOff()
                    + " accounts would be switched off and the limit is " + limit + ". Nothing was written.");
        }
        upsert(sandbox, d.upsert());
        db.batchUpdate("UPDATE staff SET active = FALSE WHERE sandbox = ? AND sourced_id = ?",
                d.switchOff().stream().map(s -> new Object[] {sandbox, s}).toList());
        return d.result();
    }

    private record Account(Person person, boolean active) {}

    private Diff compare(String sandbox, String fileName, int limit) {
        if (limit < 0 || limit > 999) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "The limit must be a whole number from 0 to 999.");
        }
        StaffFile file = file(fileName);
        Map<String, Account> now = new LinkedHashMap<>();
        db.query("SELECT * FROM staff WHERE sandbox = ? ORDER BY school_name, family_name, given_name", rs -> {
            Person p = new Person(rs.getString("sourced_id"), rs.getString("given_name"), rs.getString("family_name"),
                    rs.getString("email"), rs.getString("role"), rs.getString("school_id"), rs.getString("school_name"));
            now.put(p.id(), new Account(p, rs.getBoolean("active")));
        }, sandbox);

        List<Person> added = new ArrayList<>(), upsert = new ArrayList<>(), off = new ArrayList<>(), changedNew = new ArrayList<>();
        List<Change> changed = new ArrayList<>();
        for (Person p : file.staff().values()) {
            Account a = now.get(p.id());
            if (a == null || !a.active()) {
                added.add(p);
                upsert.add(p);
            } else if (!a.person().equals(p)) {
                changed.add(new Change(p.name(), p.school(), difference(a.person(), p)));
                changedNew.add(p);
                upsert.add(p);
            }
        }
        for (Account a : now.values()) {
            if (a.active() && !file.staff().containsKey(a.person().id())) {
                off.add(a.person());
            }
        }
        var lost = off.stream().map(Person::id).collect(Collectors.toSet());

        List<Gap> gaps = new ArrayList<>();
        int[] open = {0};
        db.query("SELECT teacher_id, evaluator_id, form, due FROM evaluation WHERE sandbox = ? ORDER BY due, id", rs -> {
            open[0]++;
            String t = rs.getString("teacher_id"), e = rs.getString("evaluator_id");
            if (lost.contains(t) || lost.contains(e)) {
                gaps.add(new Gap(rs.getString("form"), rs.getString("due"), now.get(t).person().name(),
                        now.get(e).person().name(), lost.contains(t), lost.contains(e)));
            }
        }, sandbox);

        Result r = new Result(fileName, limit, off.size() > limit, file.rows(),
                (int) now.values().stream().filter(Account::active).count(),
                count(added, "teacher"), count(changedNew, "teacher"), count(off, "teacher"),
                count(added, "administrator"), count(changedNew, "administrator"), count(off, "administrator"),
                off.size(), reasons(now, file, added, off),
                off.stream().map(p -> new Change(p.name(), p.school(), p.role())).toList(), changed,
                added.stream().map(p -> new Change(p.name(), p.school(), p.role())).toList(), gaps, open[0]);
        return new Diff(r, upsert, off.stream().map(Person::id).toList());
    }

    private static List<String> reasons(Map<String, Account> now, StaffFile file, List<Person> added, List<Person> off) {
        List<String> out = new ArrayList<>();
        var schoolsInFile = file.staff().values().stream().map(Person::schoolId).collect(Collectors.toSet());
        off.stream().filter(p -> !schoolsInFile.contains(p.schoolId()))
                .collect(Collectors.groupingBy(Person::school, LinkedHashMap::new, Collectors.counting()))
                .forEach((school, n) -> out.add(school + " is not in the file at all: all " + n + " of its accounts are missing."));
        var newEmails = added.stream().map(Person::email).collect(Collectors.toSet());
        long sameEmail = off.stream().filter(p -> newEmails.contains(p.email())).count();
        if (sameEmail > 0) {
            out.add(sameEmail + " of the accounts to be switched off have the same email as a \"new\" person in the file: "
                    + "these look like the same people under new staff ids.");
        }
        return out;
    }

    private static String difference(Person was, Person is) {
        List<String> d = new ArrayList<>();
        if (!was.schoolId().equals(is.schoolId())) {
            d.add("school: " + was.school() + " to " + is.school());
        }
        if (!was.name().equals(is.name())) {
            d.add("name: " + was.name() + " to " + is.name());
        }
        if (!was.email().equals(is.email())) {
            d.add("new email address");
        }
        if (!was.role().equals(is.role())) {
            d.add("role: " + was.role() + " to " + is.role());
        }
        return String.join(", ", d);
    }

    private static int count(List<Person> people, String role) {
        return (int) people.stream().filter(p -> p.role().equals(role)).count();
    }
}
