package demo.flow.app;

/** One message as it arrives: the sender's Message-ID and what came with it. */
public record Inbound(String messageId, String partner, String flow, String document) {
}
