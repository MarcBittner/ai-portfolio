package desk;

public record Finding(String identity, Type type, int minute, String evidence) {
    public enum Type {
        CREDENTIAL_GUESSING("Credential guessing", Response.SUSPEND_ACCOUNT),
        SESSION_REUSE("Stolen session", Response.REVOKE_SESSIONS),
        PRIVILEGE_ESCALATION("Privilege escalation", Response.REMOVE_ROLE),
        LATERAL_MOVEMENT("Lateral movement", Response.HOLD_HOSTS),
        AGENT_OUT_OF_SCOPE("AI agent outside its delegation", Response.SUSPEND_ACCOUNT);

        public final String label;
        public final Response response;

        Type(String label, Response response) {
            this.label = label;
            this.response = response;
        }
    }

    public enum Response {
        REVOKE_SESSIONS("Revoke sessions"),
        HOLD_HOSTS("Revoke sessions and hold new hosts"),
        SUSPEND_ACCOUNT("Suspend account"),
        REMOVE_ROLE("Remove role and suspend");

        public final String label;

        Response(String label) {
            this.label = label;
        }
    }

    public String id() {
        return type.name() + ":" + identity;
    }
}
