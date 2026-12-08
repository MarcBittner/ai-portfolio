package lab;

/** Canonical records. Prices are basis points of probability (0..10000) so all arithmetic is exact integers. */
public final class Model {
    private Model() {}

    public record Book(String venue, String market, int bidBp, int askBp, int size, long ts, long seq, int raw) {
        public int midBp() { return (bidBp + askBp) / 2; }
        public boolean tradable() { return size > 0; }
    }

    public record Reject(int raw, String kind, String venue, String market, String detail) {}

    public record Alert(int id, String kind, String market, String venue, long ts, int raw, String detail) {}

    public record Label(int raw, String kind, String market, String venue) {}
}
