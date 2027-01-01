package labfeed;

/** One record of the topic: where it sits, which lab message it is, whose it is. */
public record Message(String id, String patient, int partition, long offset, String body) {}
