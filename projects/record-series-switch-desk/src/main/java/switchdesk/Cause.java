package switchdesk;

/** Every way a record can differ, worst harm first. */
public enum Cause {
    OPENED("access", "Closed records would open", "Readers would see records the law or the donor keeps closed."),
    MISSING("record", "Records are missing", "The new system does not have them at all."),
    FILE("file", "Files changed on the way", "The file no longer matches the checksum taken when the records arrived."),
    FILE_DAMAGED("damage", "Files were damaged before the move", "The old system already holds a file that fails its checksum. No rule can repair it."),
    CLOSED_OFF("access", "Open records would close", "Readers would lose records they can use today."),
    CENTURY("date", "Dates land in the wrong century", "Date searches would miss these records."),
    DATE("date", "Dates differ", "Date searches would miss these records."),
    TITLE_CHARS("title", "Titles have broken characters", "Title searches would miss these records."),
    TITLE_CUT("title", "Titles are cut short", "Part of the description is gone."),
    TITLE("title", "Titles differ", "The new system describes another record, or an older version of it."),
    EXTRA("record", "Records exist only in the new system", "Nobody can say where they came from.");

    final String field;
    final String heading;
    final String harm;

    Cause(String field, String heading, String harm) {
        this.field = field;
        this.heading = heading;
        this.harm = harm;
    }
}
