package outagereview;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Reads the table and the insert, and decides whether a reading that arrives twice is stored once. */
public final class StoreSql {
    public enum Once { YES, NO_KEY, KEY_DOES_NOT_IDENTIFY_READING, NO_ON_CONFLICT, CONFLICT_TARGET_HAS_NO_KEY }

    private static final Pattern INSERT =
            Pattern.compile("(?i)\\binsert\\s+into\\s+([\\w.\"]+)\\s*\\(([^)]*)\\)");
    private static final Pattern CONFLICT =
            Pattern.compile("(?i)\\bon\\s+conflict\\b\\s*(\\(([^)]*)\\)|on\\s+constraint\\s+\\w+)?\\s*do\\s+(nothing|update)\\b");
    private static final Pattern SERVER_VALUE =
            Pattern.compile("(?i)\\bnow\\s*\\(|clock_timestamp|current_timestamp|gen_random_uuid|nextval");
    private static final Pattern DEVICE = Pattern.compile("(?i).*(device|serial|thing|probe|sensor|valve).*");
    private static final Pattern READING =
            Pattern.compile("(?i)seq|sequence|seq_no|reading_no|reading_id|message_id|recorded_at|measured_at|taken_at");

    private final String text;
    private final String code;
    private final String table;
    private final int insertAt;
    private final int insertEnd;
    private final int createEnd;
    private final Map<String, String> columns = new LinkedHashMap<>();
    private final Set<String> fromDevice = new LinkedHashSet<>();
    private final List<Set<String>> keys = new ArrayList<>();

    public StoreSql(String text) {
        this.text = text;
        this.code = blank(text);
        Matcher insert = INSERT.matcher(code);
        if (!insert.find()) throw unreadable(0, "No \"insert into table (columns)\" statement was found.");
        table = name(insert.group(1));
        insertAt = insert.start();
        List<String> inserted = split(insert.group(2)).stream().map(StoreSql::name).toList();
        int semicolon = code.indexOf(';', insertAt);
        insertEnd = semicolon < 0 ? code.stripTrailing().length() : semicolon;
        if (INSERT.matcher(code).region(insertEnd, code.length()).find()) {
            throw unreadable(insertEnd, "There is more than one insert. Keep the one that stores readings.");
        }

        Matcher create = Pattern.compile("(?i)\\bcreate\\s+table\\s+(?:if\\s+not\\s+exists\\s+)?([\\w.\"]+)\\s*\\(").matcher(code);
        int open = -1;
        while (open < 0 && create.find()) if (name(create.group(1)).equals(table)) open = create.end() - 1;
        if (open < 0) throw unreadable(insertAt, "The insert writes to " + table + ", but there is no \"create table " + table + "\".");
        int close = closing(open);
        int end = code.indexOf(';', close);
        createEnd = end < 0 ? close + 1 : end + 1;
        readTable(code.substring(open + 1, close));
        readIndexes();

        for (String c : inserted) {
            if (!columns.containsKey(c)) throw unreadable(insertAt, "The insert names column " + c + ", which " + table + " does not have.");
        }
        List<String> values = values();
        for (int i = 0; i < inserted.size(); i++) {
            boolean server = i < values.size() && SERVER_VALUE.matcher(values.get(i)).find();
            if (!server) fromDevice.add(inserted.get(i));
        }
    }

    private void readTable(String body) {
        for (String item : split(body)) {
            Matcher constraint = Pattern.compile("(?is)^(?:constraint\\s+\\w+\\s+)?(?:primary\\s+key|unique)\\s*\\(([^)]*)\\).*").matcher(item);
            if (constraint.matches()) {
                keys.add(columnSet(constraint.group(1)));
                continue;
            }
            Matcher column = Pattern.compile("(?s)^\"?(\\w+)\"?\\s+(.*)$").matcher(item);
            if (!column.matches() || column.group(1).matches("(?i)constraint|foreign|check|exclude|like")) continue;
            String name = name(column.group(1));
            columns.put(name, column.group(2));
            if (Pattern.compile("(?i)\\bprimary\\s+key\\b|\\bunique\\b").matcher(column.group(2)).find()) keys.add(Set.of(name));
        }
    }

    private void readIndexes() {
        // A partial index does not cover every row, so it cannot stop every repeat.
        Matcher index = Pattern.compile("(?i)\\bcreate\\s+unique\\s+index\\b[^;(]*?\\bon\\s+(?:only\\s+)?([\\w.\"]+)\\s*\\(([^)]*)\\)([^;]*)").matcher(code);
        while (index.find()) {
            if (name(index.group(1)).equals(table) && !index.group(3).toLowerCase(Locale.ROOT).contains("where")) {
                keys.add(columnSet(index.group(2)));
            }
        }
        Matcher alter = Pattern.compile("(?i)\\balter\\s+table\\s+(?:only\\s+)?([\\w.\"]+)\\s+add\\s+(?:constraint\\s+\\w+\\s+)?(?:primary\\s+key|unique)\\s*\\(([^)]*)\\)").matcher(code);
        while (alter.find()) if (name(alter.group(1)).equals(table)) keys.add(columnSet(alter.group(2)));
    }

    public Once once() {
        List<Set<String>> good = keys.stream().filter(this::identifiesReading).toList();
        if (good.isEmpty()) return keys.isEmpty() ? Once.NO_KEY : Once.KEY_DOES_NOT_IDENTIFY_READING;
        Matcher conflict = CONFLICT.matcher(code).region(insertAt, insertEnd);
        if (!conflict.find()) return Once.NO_ON_CONFLICT;
        if (conflict.group(2) != null && !good.contains(columnSet(conflict.group(2)))) return Once.CONFLICT_TARGET_HAS_NO_KEY;
        return Once.YES;
    }

    private boolean identifiesReading(Set<String> key) {
        for (String c : key) {
            String definition = columns.getOrDefault(c, "").toLowerCase(Locale.ROOT);
            // A value the server makes up is new on every delivery, so the repeat looks like a new row.
            if (!fromDevice.contains(c) || definition.contains("generated") || definition.startsWith("serial") || definition.startsWith("bigserial")) return false;
        }
        boolean device = key.stream().anyMatch(c -> DEVICE.matcher(c).matches());
        if (device) return key.size() > 1;
        return key.size() == 1 && columns.getOrDefault(key.iterator().next(), "").toLowerCase(Locale.ROOT).startsWith("uuid");
    }

    public boolean bulk() {
        return Pattern.compile("(?i)\\bunnest\\s*\\(|jsonb?_(?:to|populate)_recordset").matcher(code.substring(insertAt, insertEnd)).find();
    }

    public int insertLine() { return Files3.lineAt(text, insertAt); }

    /** The text with a key and an ON CONFLICT clause, or empty when no column numbers a device's readings. */
    public Optional<String> withOnce() {
        Set<String> key = keys.stream().filter(this::identifiesReading).findFirst().orElse(null);
        String index = "";
        if (key == null) {
            String device = fromDevice.stream().filter(c -> DEVICE.matcher(c).matches()).findFirst().orElse(null);
            String reading = fromDevice.stream().filter(c -> READING.matcher(c).matches()).findFirst().orElse(null);
            if (device == null || reading == null) return Optional.empty();
            key = new LinkedHashSet<>(List.of(device, reading));
            index = "\n\ncreate unique index " + table + "_once on " + table + " (" + String.join(", ", key) + ");";
        }
        String clause = "on conflict (" + String.join(", ", key) + ") do nothing";
        Matcher conflict = CONFLICT.matcher(code).region(insertAt, insertEnd);
        StringBuilder out = new StringBuilder(text);
        if (conflict.find()) {
            out.replace(conflict.start(), conflict.end(), clause);
        } else {
            Matcher returning = Pattern.compile("(?i)\\breturning\\b").matcher(code).region(insertAt, insertEnd);
            if (returning.find()) out.insert(returning.start(), clause + "\n");
            else out.insert(code.substring(0, insertEnd).stripTrailing().length(), "\n" + clause);
        }
        // The insert follows the table in the sample but not in every file.
        int at = createEnd <= insertAt ? createEnd : createEnd + out.length() - text.length();
        out.insert(at, index);
        return Optional.of(out.toString());
    }

    /** The text with a one-statement-per-batch insert, or empty when the values are not plain parameters. */
    public Optional<String> withBulk() {
        Matcher values = Pattern.compile("(?i)\\bvalues\\s*\\(([^)]*)\\)").matcher(code).region(insertAt, insertEnd);
        if (!values.find()) return Optional.empty();
        List<String> parameters = split(values.group(1));
        List<String> names = split(INSERT.matcher(code).results().findFirst().orElseThrow().group(2)).stream().map(StoreSql::name).toList();
        if (parameters.size() != names.size() || !parameters.stream().allMatch(p -> p.matches("\\$\\d+|\\?"))) return Optional.empty();
        List<String> arrays = new ArrayList<>();
        for (int i = 0; i < names.size(); i++) arrays.add(parameters.get(i) + "::" + type(columns.get(names.get(i))) + "[]");
        return Optional.of(text.substring(0, values.start())
                + "select * from unnest(" + String.join(", ", arrays) + ")" + text.substring(values.end()));
    }

    private static String type(String definition) {
        Matcher m = Pattern.compile("(?i)^(double\\s+precision|\\w+)").matcher(definition);
        return m.find() ? m.group(1).toLowerCase(Locale.ROOT) : "text";
    }

    private List<String> values() {
        Matcher values = Pattern.compile("(?i)\\bvalues\\s*\\(").matcher(code).region(insertAt, insertEnd);
        if (!values.find()) return List.of();
        int close = closing(values.end() - 1);
        return split(code.substring(values.end(), close));
    }

    private int closing(int open) {
        int depth = 0;
        for (int i = open; i < code.length(); i++) {
            if (code.charAt(i) == '(') depth++;
            if (code.charAt(i) == ')' && --depth == 0) return i;
        }
        throw unreadable(open, "A bracket is opened and never closed.");
    }

    private static List<String> split(String list) {
        List<String> out = new ArrayList<>();
        int depth = 0;
        int from = 0;
        for (int i = 0; i < list.length(); i++) {
            char c = list.charAt(i);
            if (c == '(') depth++;
            if (c == ')') depth--;
            if (c == ',' && depth == 0) {
                out.add(list.substring(from, i).trim());
                from = i + 1;
            }
        }
        out.add(list.substring(from).trim());
        return out.stream().filter(s -> !s.isEmpty()).toList();
    }

    private static Set<String> columnSet(String list) {
        Set<String> out = new LinkedHashSet<>();
        for (String c : split(list)) out.add(name(c.split("\\s+")[0]));
        return out;
    }

    private static String name(String raw) { return raw.replace("\"", "").trim().toLowerCase(Locale.ROOT); }

    private UnreadableException unreadable(int offset, String message) {
        return new UnreadableException(Files3.SQL, Files3.lineAt(text, offset), message);
    }

    /** Replaces comments with spaces so that a commented-out clause does not count. */
    static String blank(String text) {
        StringBuilder out = new StringBuilder(text);
        Matcher m = Pattern.compile("/\\*(?s:.*?)\\*/|--[^\\n]*").matcher(text);
        while (m.find()) {
            for (int i = m.start(); i < m.end(); i++) if (out.charAt(i) != '\n') out.setCharAt(i, ' ');
        }
        return out.toString();
    }
}
