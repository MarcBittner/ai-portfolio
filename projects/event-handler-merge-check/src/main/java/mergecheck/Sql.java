package mergecheck;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Lets through only the SQL a handler and its tables need. The database could otherwise read files or run code. */
final class Sql {
    private static final Pattern TOKEN = Pattern.compile("'(?:[^']|'')*'|\"[^\"]*\"|[A-Za-z_][A-Za-z_0-9]*|\\d+(?:\\.\\d+)?|--[^\\n]*|\\S");
    private static final Set<String> CALLS = Set.of("COUNT", "SUM", "MIN", "MAX", "AVG", "COALESCE", "NULLIF", "ABS", "GREATEST", "LEAST", "LOWER", "UPPER", "TRIM", "NOW", "CURRENT_TIMESTAMP",
        "VARCHAR", "CHAR", "CHARACTER", "VARYING", "DECIMAL", "NUMERIC", "TIMESTAMP", "KEY", "UNIQUE", "CHECK", "VALUES", "IN", "EXISTS", "AND", "OR", "NOT", "WHERE", "ON", "AS", "SET", "SELECT", "FROM", "BY", "THEN", "WHEN", "ELSE", "UNION", "ALL", "USING");
    private static final Set<String> NEVER = Set.of("ALIAS", "TRIGGER", "ENGINE", "LINKED", "EXTERNAL", "SCRIPT", "RUNSCRIPT", "CALL", "GRANT", "USER", "ROLE", "SCHEMA", "INFORMATION_SCHEMA", "DROP", "RECURSIVE", "AGGREGATE", "CONSTANT", "DOMAIN", "SEQUENCE", "VIEW", "FILE_READ", "CSVREAD", "SHUTDOWN", "EXECUTE");

    private Sql() {
    }

    static List<String> tokens(String sql) {
        var out = new ArrayList<String>();
        Matcher m = TOKEN.matcher(sql);
        while (m.find()) if (!m.group().startsWith("--")) out.add(m.group());
        return out;
    }

    private static void words(String sql, String where) {
        List<String> t = tokens(sql);
        for (int i = 0; i < t.size(); i++) {
            String w = t.get(i).toUpperCase(Locale.ROOT);
            if (w.equals("\"") || w.startsWith("\"") || w.equals("`") || w.equals("$") || w.equals("/") && i + 1 < t.size() && t.get(i + 1).equals("*"))
                throw new Unsupported(where + ": write names without quotes, and no block comments.");
            if (NEVER.contains(w)) throw new Unsupported(where + ": " + w + " is not allowed on the bench.");
            boolean name = Character.isLetter(w.charAt(0)) || w.charAt(0) == '_';
            boolean table = i > 0 && (t.get(i - 1).equalsIgnoreCase("INTO") || t.get(i - 1).equalsIgnoreCase("TABLE") || t.get(i - 1).equalsIgnoreCase("REFERENCES") || t.get(i - 1).equalsIgnoreCase("EXISTS"))
                || i > 1 && t.get(i - 2).equalsIgnoreCase("INDEX") || i > 1 && t.get(i - 2).equalsIgnoreCase("ON");
            if (name && !table && i + 1 < t.size() && t.get(i + 1).equals("(") && !CALLS.contains(w))
                throw new Unsupported(where + ": the bench does not know the SQL function " + t.get(i) + ".");
        }
    }

    /** A write that multiplies tables could fill the memory within one statement. */
    private static void oneTable(String sql, String where) {
        int from = -1, depth = 0;
        for (String w : tokens(sql)) {
            String up = w.toUpperCase(Locale.ROOT);
            if (w.equals("(")) depth++;
            if (w.equals(")") && depth-- == from) from = -1;
            if (up.equals("FROM") || up.equals("USING")) from = depth;
            else if (from == depth && Set.of("WHERE", "GROUP", "ORDER", "UNION", "ON").contains(up)) from = -1;
            if (up.equals("JOIN") || w.equals(",") && from == depth) throw new Unsupported(where + ": the bench does not write rows from two tables at once.");
        }
    }

    static void statement(String sql, boolean query, long line) {
        String where = "Line " + line;
        if (sql.length() > 2000) throw new Unsupported(where + ": the SQL is longer than 2,000 characters.");
        List<String> t = tokens(sql);
        String first = t.isEmpty() ? "" : t.get(0).toUpperCase(Locale.ROOT);
        if (query ? !first.equals("SELECT") : !Set.of("INSERT", "UPDATE", "DELETE", "MERGE").contains(first))
            throw new Unsupported(where + ": " + (query ? "a query must start with SELECT." : "an update must start with INSERT, UPDATE, DELETE or MERGE."));
        if (t.contains(";")) throw new Unsupported(where + ": one SQL statement at a time, without a semicolon.");
        words(sql, where);
        if (!query) oneTable(sql, where);
    }

    /** The CREATE TABLE, CREATE INDEX and INSERT statements of a schema, in order. */
    static List<String> schema(String text) {
        if (text == null || text.isBlank()) throw new Unsupported("Add the tables the handler uses.");
        if (text.length() > 6000) throw new Unsupported("The tables are longer than 6,000 characters.");
        if (text.lines().count() > 400) throw new Unsupported("The tables are longer than 400 lines.");
        var out = new ArrayList<String>();
        var one = new StringBuilder();
        Matcher m = Pattern.compile("'(?:[^']|'')*'|--[^\\n]*|;|[^;'-]+|.", Pattern.DOTALL).matcher(text);
        while (m.find()) {
            String s = m.group();
            if (s.startsWith("--")) continue;
            if (!s.equals(";")) one.append(s);
            else {
                if (!one.toString().isBlank()) out.add(one.toString().strip());
                one.setLength(0);
            }
        }
        if (!one.toString().isBlank()) out.add(one.toString().strip());
        if (out.size() > 30) throw new Unsupported("The tables have more than 30 statements.");
        for (String s : out) {
            List<String> t = tokens(s).stream().map(x -> x.toUpperCase(Locale.ROOT)).toList();
            boolean ok = t.get(0).equals("INSERT") || t.get(0).equals("CREATE") && t.size() > 2 && (t.get(1).equals("TABLE") || t.get(1).equals("INDEX") || t.get(1).equals("UNIQUE") && t.get(2).equals("INDEX"));
            if (!ok || t.get(0).equals("CREATE") && t.contains("SELECT")) throw new Unsupported("Tables: only CREATE TABLE, CREATE INDEX and INSERT are allowed.");
            words(s, "Tables");
            if (t.get(0).equals("INSERT")) oneTable(s, "Tables");
        }
        return out;
    }
}
