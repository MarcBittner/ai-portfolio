package burst;

public record Order(String orderId, long cents) {
    String fingerprint() {
        return Integer.toHexString((orderId + "|" + cents).hashCode()) + ":" + cents;
    }
}
