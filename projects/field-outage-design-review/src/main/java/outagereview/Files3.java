package outagereview;

/** The three files that together decide what happens to a reading. */
public record Files3(
        String firmware,
        String terraform,
        String sql) {

    public static final String FIRMWARE = "device.h";
    public static final String TERRAFORM = "ingest.tf";
    public static final String SQL = "readings.sql";

    public Files3 withFirmware(String text) { return new Files3(text, terraform, sql); }

    public Files3 withTerraform(String text) { return new Files3(firmware, text, sql); }

    public Files3 withSql(String text) { return new Files3(firmware, terraform, text); }

    public void check() {
        size(FIRMWARE, firmware);
        size(TERRAFORM, terraform);
        size(SQL, sql);
    }

    private static void size(String name, String text) {
        if (text == null || text.isBlank()) throw new UnreadableException(name, 1, "The file is empty.");
        if (text.length() > 60_000) throw new UnreadableException(name, 1, "The file is longer than 60,000 characters.");
        if (text.lines().count() > 1500) throw new UnreadableException(name, 1, "The file is longer than 1,500 lines.");
    }

    static int lineAt(String text, int offset) {
        int line = 1;
        for (int i = 0; i < offset && i < text.length(); i++) if (text.charAt(i) == '\n') line++;
        return line;
    }
}
