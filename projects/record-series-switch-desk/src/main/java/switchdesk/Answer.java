package switchdesk;

/** What a system says about one record when somebody asks. Both systems are compared on this, never on their tables. */
public record Answer(String id, String title, String date, Access access, String sha256) {}
