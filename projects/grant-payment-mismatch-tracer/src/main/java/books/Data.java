package books;

import java.time.Instant;
import java.time.ZoneId;
import java.util.List;

/** Invented grants for one foundation whose fiscal year runs July to June. */
final class Data {
    static final ZoneId FOUNDATION_ZONE = ZoneId.of("America/Chicago");
    static final int FISCAL_YEAR = 2026;

    record Version(int version, long cents, int installments) {}

    record Grant(String id, String name, List<Version> versions, List<Instant> releases) {
        Version latest() {
            return versions.get(versions.size() - 1);
        }
    }

    private static Instant at(String local) {
        return java.time.LocalDateTime.parse(local).atZone(FOUNDATION_ZONE).toInstant();
    }

    static final List<Grant> GRANTS = List.of(
            new Grant("G-101", "Riverside Literacy Project", List.of(new Version(1, 10_000_000, 3)),
                    List.of(at("2025-09-15T10:00"), at("2026-01-15T10:00"), at("2026-05-15T10:00"))),
            new Grant("G-102", "Community Food Pantry", List.of(new Version(1, 6_000_000, 2), new Version(2, 4_500_000, 2)),
                    List.of(at("2025-10-01T10:00"), at("2026-04-01T10:00"))),
            new Grant("G-103", "Youth Music Workshop", List.of(new Version(1, 2_400_000, 1)),
                    List.of(at("2025-11-03T10:00"))),
            new Grant("G-104", "Trail Restoration Fund", List.of(new Version(1, 1_800_000, 1)),
                    List.of(at("2026-06-30T21:30"))),
            new Grant("G-105", "Senior Transport Network", List.of(new Version(1, 5_200_000, 2)),
                    List.of(at("2025-08-20T10:00"), at("2026-02-20T10:00"))));

    static Grant grant(String id) {
        return GRANTS.stream().filter(g -> g.id().equals(id)).findFirst().orElse(null);
    }

    private Data() {}
}
