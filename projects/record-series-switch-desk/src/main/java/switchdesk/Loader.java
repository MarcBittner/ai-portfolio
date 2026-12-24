package switchdesk;

import java.io.ByteArrayOutputStream;
import java.nio.charset.Charset;

/** Turns one old row into a new one. No database, so a rule can be tried on a whole series without writing anything. */
final class Loader {
    private Loader() {}

    static NewRow load(OldRow row, Series series, Rules rules, Decision decision) {
        var charset = Charset.forName(rules.text().name().replace('_', '-'));
        int two = Integer.parseInt(row.yy());
        int year = switch (rules.year()) {
            case PIVOT_30 -> two <= 30 ? 2000 + two : 1900 + two;
            case ALWAYS_19 -> 1900 + two;
            case SERIES_START -> OldSystem.year(row.yy(), series);
        };
        byte[] file = decision == Decision.USE_SPARE ? row.spare() : row.file();
        if (rules.files() == Rules.Files.TEXT && row.fileName().endsWith(".txt")) file = withoutCarriageReturns(file);
        return new NewRow(row.id(), row.series(), new String(row.title(), charset).stripTrailing(),
            Dates.text(year, row.month(), row.day(), row.about()), rules.accessFor(row.code()), row.fileName(), file,
            decision == Decision.CARRY_DAMAGED ? "File was already damaged in the old system. No good copy was found." : null, row.rev());
    }

    private static byte[] withoutCarriageReturns(byte[] in) {
        var out = new ByteArrayOutputStream(in.length);
        for (int i = 0; i < in.length; i++) {
            if (in[i] == '\r' && i + 1 < in.length && in[i + 1] == '\n') continue;
            out.write(in[i]);
        }
        return out.toByteArray();
    }
}
