package desk;

import java.util.*;
import java.util.stream.Collectors;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
class Desk {
    static final int RELEASE_WEEKS = 8;
    static final int REVIEW_LIMIT = 10;

    record ChangeView(String id, String title, String writtenBy, String owner, List<String> reviewers,
                      int reviewersNeeded, String sensitiveArea, List<String> holds) {}

    record CommitmentView(String id, String pod, String title, String outcome, int points, List<String> needs,
                          boolean deferred, Double chance, Integer likelyWeek, int held, List<ChangeView> changes) {}

    record PersonView(String name, String pod, boolean senior, int reviews, int daysSinceOneOnOne,
                      int nightPages, List<String> flags) {}

    record PodView(String id, String name, String lead) {}

    record Board(int releaseWeeks, double releaseChance, int heldChanges, List<PodView> pods,
                 List<CommitmentView> commitments, List<PersonView> people) {}

    private final JdbcClient db;

    Desk(JdbcClient db) {
        this.db = db;
    }

    Board board(String workspace) {
        List<PodView> pods = db.sql("select id, name, lead from pod order by name").query(PodView.class).list();
        Map<String, List<String>> needs = new HashMap<>();
        db.sql("select commitment_id, needs_id from dependency order by needs_id").query((rs, i) ->
                needs.computeIfAbsent(rs.getString(1), k -> new ArrayList<>()).add(rs.getString(2))).list();
        Set<String> deferred = deferred(workspace);
        Map<String, List<ChangeView>> changes = new HashMap<>();
        for (var entry : changes(workspace).entrySet()) {
            Gate.Change c = entry.getValue().change();
            changes.computeIfAbsent(entry.getValue().commitment(), k -> new ArrayList<>()).add(new ChangeView(c.id(),
                    c.title(), c.writtenBy(), c.owner(), c.reviewers(), c.reviewersNeeded(), c.sensitiveArea(), Gate.holds(c)));
        }
        List<Forecast.Item> items = db.sql("select id, pod_id, rank_in_pod, points from commitment").query((rs, i) ->
                        new Forecast.Item(rs.getString(1), rs.getString(2), rs.getInt(3), rs.getInt(4),
                                needs.getOrDefault(rs.getString(1), List.of()))).list()
                .stream().filter(i -> !deferred.contains(i.id())).toList();
        Map<String, List<Integer>> weekly = new HashMap<>();
        db.sql("select pod_id, points from throughput order by pod_id, week").query((rs, i) ->
                weekly.computeIfAbsent(rs.getString(1), k -> new ArrayList<>()).add(rs.getInt(2))).list();
        Map<String, int[]> history = new HashMap<>();
        weekly.forEach((pod, values) -> history.put(pod, values.stream().mapToInt(Integer::intValue).toArray()));
        Forecast.Outcome outcome = Forecast.run(items, history, RELEASE_WEEKS);

        List<CommitmentView> commitments = db.sql(
                        "select id, pod_id, title, outcome, points from commitment order by pod_id, rank_in_pod")
                .query((rs, i) -> {
                    String id = rs.getString("id");
                    List<ChangeView> own = changes.getOrDefault(id, List.of());
                    return new CommitmentView(id, rs.getString("pod_id"), rs.getString("title"), rs.getString("outcome"),
                            rs.getInt("points"), needs.getOrDefault(id, List.of()), deferred.contains(id),
                            outcome.chance().get(id), outcome.likelyWeek().get(id),
                            (int) own.stream().filter(c -> !c.holds().isEmpty()).count(), own);
                }).list();
        int held = commitments.stream().filter(c -> !c.deferred()).mapToInt(CommitmentView::held).sum();
        return new Board(RELEASE_WEEKS, outcome.releaseChance(), held, pods, commitments, people(workspace));
    }

    private List<PersonView> people(String workspace) {
        Map<String, Integer> signed = new HashMap<>();
        db.sql("select reviewer, count(*) from sign_off where workspace = ? group by reviewer").param(workspace)
                .query((rs, i) -> signed.put(rs.getString(1), rs.getInt(2))).list();
        return db.sql("select name, pod_id, senior, reviews_this_week, days_since_one_on_one, night_pages from person order by pod_id, senior desc, name")
                .query((rs, i) -> {
                    int reviews = rs.getInt(4) + signed.getOrDefault(rs.getString(1), 0);
                    int days = rs.getInt(5);
                    int pages = rs.getInt(6);
                    List<String> flags = new ArrayList<>();
                    if (reviews > REVIEW_LIMIT) flags.add("Too many reviews");
                    if (days > 30) flags.add("One-on-one overdue");
                    if (pages >= 3) flags.add("Paged at night");
                    return new PersonView(rs.getString(1), rs.getString(2), rs.getBoolean(3), reviews, days, pages, flags);
                }).list();
    }

    private record Held(String commitment, Gate.Change change) {}

    private Map<String, Held> changes(String workspace) {
        Map<String, List<String>> signed = new HashMap<>();
        db.sql("select change_id, reviewer from sign_off where workspace = ? order by at, reviewer").param(workspace)
                .query((rs, i) -> signed.computeIfAbsent(rs.getString(1), k -> new ArrayList<>()).add(rs.getString(2))).list();
        Map<String, Held> changes = new LinkedHashMap<>();
        db.sql("select * from change_request order by id").query((rs, i) -> {
            String id = rs.getString("id");
            List<String> reviewers = new ArrayList<>();
            for (String column : List.of("first_reviewer", "second_reviewer")) {
                if (rs.getString(column) != null) reviewers.add(rs.getString(column));
            }
            reviewers.addAll(signed.getOrDefault(id, List.of()));
            return changes.put(id, new Held(rs.getString("commitment_id"), new Gate.Change(id, rs.getString("title"),
                    rs.getString("written_by"), rs.getString("owner"), reviewers, rs.getBoolean("tests_pass"),
                    rs.getString("sensitive_area"), rs.getString("ungranted_tool"))));
        }).list();
        return changes;
    }

    private Set<String> deferred(String workspace) {
        return new HashSet<>(db.sql("select commitment_id from deferral where workspace = ?").param(workspace)
                .query(String.class).list());
    }

    @Transactional
    void signOff(String workspace, String changeId, String reviewer) {
        Held held = changes(workspace).get(changeId);
        if (held == null) throw refusal(404, "No such change.");
        Boolean senior = db.sql("select senior from person where name = ?").param(reviewer)
                .query(Boolean.class).optional().orElse(null);
        if (senior == null) throw refusal(422, "Pick a reviewer from the list.");
        Gate.refuse(held.change(), reviewer).ifPresent(r -> {
            throw refusal(r.status(), r.message());
        });
        if (!senior) throw refusal(422, reviewer + " is not a senior engineer. Release reviews need a senior.");
        db.sql("insert into sign_off (workspace, change_id, reviewer) values (?, ?, ?)")
                .params(workspace, changeId, reviewer).update();
    }

    @Transactional
    void defer(String workspace, String id) {
        String title = title(id);
        Set<String> deferred = deferred(workspace);
        if (deferred.contains(id)) return;
        List<String> waiting = db.sql("select commitment_id from dependency where needs_id = ?").param(id)
                .query(String.class).list().stream().filter(c -> !deferred.contains(c)).map(this::title).toList();
        if (!waiting.isEmpty()) {
            throw refusal(409, "\"" + title + "\" cannot move yet: " + waiting.stream().map(t -> "\"" + t + "\"")
                    .collect(Collectors.joining(" and ")) + " waits on it. Move that first.");
        }
        db.sql("insert into deferral (workspace, commitment_id) values (?, ?)").params(workspace, id).update();
    }

    @Transactional
    void restore(String workspace, String id) {
        title(id);
        Set<String> deferred = deferred(workspace);
        List<String> missing = db.sql("select needs_id from dependency where commitment_id = ?").param(id)
                .query(String.class).list().stream().filter(deferred::contains).map(this::title).toList();
        if (!missing.isEmpty()) throw refusal(409, "Bring back \"" + missing.get(0) + "\" first.");
        db.sql("delete from deferral where workspace = ? and commitment_id = ?").params(workspace, id).update();
    }

    @Transactional
    void reset(String workspace) {
        db.sql("delete from sign_off where workspace = ?").param(workspace).update();
        db.sql("delete from deferral where workspace = ?").param(workspace).update();
    }

    /** The note a manager sends Product, built only from the board so it cannot claim more than the data. */
    String update(String workspace) {
        Board board = board(workspace);
        StringBuilder out = new StringBuilder("Release 2027.1, " + board.releaseWeeks() + " weeks out\n")
                .append("Chance that everything in scope ships on time: ").append(percent(board.releaseChance())).append("\n");
        List<CommitmentView> in = board.commitments().stream().filter(c -> !c.deferred()).toList();
        section(out, "At risk", in.stream().filter(c -> c.chance() < 0.85)
                .map(c -> c.title() + ": " + percent(c.chance()) + " by the date, likely week " + c.likelyWeek()).toList());
        section(out, "Held at the release gate", in.stream().flatMap(c -> c.changes().stream())
                .filter(c -> !c.holds().isEmpty())
                .map(c -> c.id() + " " + c.title() + ": " + String.join("; ", c.holds())).toList());
        section(out, "Moved to the next release", board.commitments().stream().filter(CommitmentView::deferred)
                .map(CommitmentView::title).toList());
        section(out, "Team", board.people().stream().filter(p -> !p.flags().isEmpty())
                .map(p -> p.name() + ": " + String.join(", ", p.flags()).toLowerCase(Locale.ROOT)).toList());
        return out.toString();
    }

    private static void section(StringBuilder out, String heading, List<String> lines) {
        if (lines.isEmpty()) return;
        out.append('\n').append(heading).append('\n');
        lines.forEach(l -> out.append("- ").append(l).append('\n'));
    }

    static String percent(double chance) {
        return Math.round(chance * 100) + "%";
    }

    private String title(String id) {
        return db.sql("select title from commitment where id = ?").param(id).query(String.class).optional()
                .orElseThrow(() -> refusal(404, "No such commitment."));
    }

    private static ResponseStatusException refusal(int status, String message) {
        return new ResponseStatusException(org.springframework.http.HttpStatusCode.valueOf(status), message);
    }
}
