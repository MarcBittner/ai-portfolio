package demo.cc;

/** One call state change, whichever platform sent it. */
public record CallEvent(String platform, String eventId, String callRef, String extension, String phone,
                        String state, long eventMs, String body) {
}
