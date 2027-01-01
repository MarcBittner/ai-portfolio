package demo.flow.app;

/** The five facts on show about a flow. */
public record Facts(Format format, Protocol protocol, Answer answer, long bytes, Change change) {

    public enum Format {
        X12_850("X12 850: a standard electronic purchase order", true),
        X12_856("X12 856: a standard notice that goods have shipped", true),
        X12_810("X12 810: a standard electronic invoice", true),
        JSON("JSON: a short question and answer between programs", false),
        CSV("CSV: a plain table of rows", false),
        DRAWING("Drawing file: engineering design data", false);

        public final String label;
        public final boolean x12;

        Format(String label, boolean x12) {
            this.label = label;
            this.x12 = x12;
        }
    }

    public enum Protocol {
        AS2("AS2 (signed delivery over the web)"),
        API("API (their program calls ours)"),
        SFTP("SFTP (files dropped in a folder)");

        public final String label;

        Protocol(String label) {
            this.label = label;
        }
    }

    public enum Answer {
        NOW("while they wait (seconds)"),
        MINUTES("within minutes"),
        HOURS("within hours"),
        NEXT_DAY("by the next day");

        public final String label;

        Answer(String label) {
            this.label = label;
        }
    }

    public enum Change {
        MONTHLY("every month or more often"),
        FEW_A_YEAR("a few times a year"),
        YEARLY("about once a year or less");

        public final String label;

        Change(String label) {
            this.label = label;
        }
    }

    public static final long KB = 1024;
    public static final long MB = 1024 * KB;

    public String size() {
        return bytes >= MB ? bytes / MB + " MB" : bytes / KB + " KB";
    }

    public Facts with(Protocol value) {
        return new Facts(format, value, answer, bytes, change);
    }

    public Facts with(Answer value) {
        return new Facts(format, protocol, value, bytes, change);
    }

    public Facts withBytes(long value) {
        return new Facts(format, protocol, answer, value, change);
    }
}
