package switchdesk;

import java.io.IOException;
import java.io.StringReader;
import java.io.UncheckedIOException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Pattern;
import org.apache.commons.csv.CSVFormat;
import org.apache.commons.csv.CSVParser;
import org.apache.commons.csv.CSVRecord;

/** The same comparison on two exports a reader brings along. Nothing is kept. */
final class ExportCheck {
    static final int MAX_RECORDS = 5000;
    static final List<String> COLUMNS = List.of("id", "title", "date", "access", "sha256");
    private static final Pattern SHA = Pattern.compile("[0-9a-fA-F]{64}");

    private ExportCheck() {}

    static Check run(String oldCsv, String newCsv) {
        var was = read("Old export", oldCsv);
        var now = read("New export", newCsv);
        var tally = new Check.Tally();
        was.forEach((id, answer) -> {
            var other = now.get(id);
            if (other == null) {
                tally.missing(id);
                return;
            }
            var found = Compare.differences(answer, other);
            if (found.isEmpty()) tally.same();
            else tally.different(found);
        });
        now.keySet().stream().filter(id -> !was.containsKey(id)).forEach(tally::extra);
        return tally.result();
    }

    private static Map<String, Answer> read(String name, String csv) {
        if (csv == null || csv.isBlank()) throw new Invalid(name + " is empty.");
        String text = csv.startsWith("\uFEFF") ? csv.substring(1) : csv;
        var format = CSVFormat.DEFAULT.builder().setHeader().setSkipHeaderRecord(true).setIgnoreHeaderCase(true)
            .setIgnoreEmptyLines(true).setTrim(true).get();
        var out = new LinkedHashMap<String, Answer>();
        try (var parser = CSVParser.parse(new StringReader(text), format)) {
            var header = parser.getHeaderNames().stream().map(String::toLowerCase).toList();
            for (String column : COLUMNS) {
                if (!header.contains(column)) throw new Invalid(name + " has no column \"" + column + "\". The first line must name: " + String.join(", ", COLUMNS) + ".");
            }
            long line = parser.getCurrentLineNumber() + 1;
            for (CSVRecord row : parser) {
                var answer = answer(name + ", line " + line, row);
                if (out.put(answer.id(), answer) != null) throw new Invalid(name + ", line " + line + ": \"" + answer.id() + "\" is there twice.");
                if (out.size() > MAX_RECORDS) throw new Invalid(name + " has more than " + MAX_RECORDS + " records.");
                line = parser.getCurrentLineNumber() + 1;
            }
        } catch (IOException | UncheckedIOException | IllegalArgumentException | IllegalStateException e) {
            throw new Invalid(name + " is not readable as CSV. Look for a quote that is never closed or a column named twice.");
        }
        if (out.isEmpty()) throw new Invalid(name + " has a header but no records.");
        return out;
    }

    private static Answer answer(String where, CSVRecord row) {
        if (!row.isConsistent()) throw new Invalid(where + ": the number of columns differs from the first line.");
        String id = row.get("id");
        if (id.isEmpty()) throw new Invalid(where + ": the id is empty.");
        String sha = row.get("sha256");
        if (!SHA.matcher(sha).matches()) throw new Invalid(where + ": sha256 must have 64 hexadecimal characters.");
        String date;
        try {
            date = Dates.parse(row.get("date")).text();
        } catch (Invalid e) {
            throw new Invalid(where + ": " + e.getMessage());
        }
        var access = switch (row.get("access").toLowerCase()) {
            case "open" -> Access.OPEN;
            case "partly closed" -> Access.PART;
            case "closed" -> Access.CLOSED;
            default -> throw new Invalid(where + ": access must be open, partly closed or closed.");
        };
        return new Answer(id, row.get("title"), date, access, sha);
    }

    static String write(List<Answer> answers) {
        var out = new StringBuilder(String.join(",", COLUMNS)).append('\n');
        for (var a : answers) {
            out.append(CSVFormat.DEFAULT.format(a.id(), a.title(), a.date(), Compare.label(a.access()), a.sha256())).append('\n');
        }
        return out.toString();
    }
}
