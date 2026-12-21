package desk;

public record Incident(String id, String account, String tier, String kind, String codec, String code,
                       String message, int minutesOpen, boolean viewerImpact, String status) {

    public boolean enterprise() {
        return tier.equals("enterprise");
    }

    public boolean live() {
        return kind.equals("live");
    }

    public int weight() {
        return switch (tier) {
            case "enterprise" -> 3;
            case "growth" -> 2;
            default -> 1;
        };
    }
}
