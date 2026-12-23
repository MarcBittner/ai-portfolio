package desk;

/** One identity event. {@code subject} is the role for a grant and the action for an agent call. */
public record Event(int minute, String identity, Type type, String host, String session, String subject) {
    public enum Type { SIGN_IN_FAILED, SIGN_IN, SESSION_USE, ROLE_GRANT, AGENT_CALL }

    public String clock() {
        return String.format("%02d:%02d", (9 + minute / 60) % 24, minute % 60);
    }
}
