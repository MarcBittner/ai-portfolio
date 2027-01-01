package labfeed;

import java.time.Instant;
import java.util.List;
import java.util.Random;

/** The made-up lab: 36 made-up members, 12 to a partition, and a steady trickle of results. */
final class LabFeed {
    private record Test(String code, String name, String unit, double low, double high) {}

    private static final List<Test> TESTS = List.of(
            new Test("2345-7", "Glucose", "mg/dL", 70, 140),
            new Test("718-7", "Hemoglobin", "g/dL", 11, 17),
            new Test("2823-3", "Potassium", "mmol/L", 3.4, 5.2),
            new Test("4548-4", "Hemoglobin A1c", "%", 4.5, 9),
            new Test("2951-2", "Sodium", "mmol/L", 134, 146));
    private static final Test TSH = new Test("3016-3", "TSH", "mIU/L", 0.4, 4);
    private static final int MEMBERS = 36;
    /** The member whose result is malformed. Nothing else is sent for them outside the script. */
    private static final int UNLUCKY = 35;

    private final Feed feed;
    private final Random random = new Random(7);
    private int sent;
    private int turn;

    LabFeed(Feed feed) {
        this.feed = feed;
    }

    int sent() {
        return sent;
    }

    void members() {
        for (int m = 0; m < MEMBERS; m++) {
            send(m, "{\"resourceType\":\"Patient\",\"id\":\"%s\",\"meta\":{\"versionId\":\"1\",\"lastUpdated\":\"%s\"},\"active\":true}"
                    .formatted(member(m), Instant.now()));
        }
    }

    /** One result on each partition. */
    void results(int rounds) {
        for (int i = 0; i < rounds * Feed.PARTITIONS; i++) {
            int partition = turn % Feed.PARTITIONS;
            int member = partition + Feed.PARTITIONS * random.nextInt(MEMBERS / Feed.PARTITIONS - 1);
            Test t = TESTS.get(turn++ % TESTS.size());
            double value = Math.round((t.low() + random.nextDouble() * (t.high() - t.low())) * 10) / 10.0;
            send(member, observation("obs-" + (sent + 1), 1, member, t, String.valueOf(value)));
        }
    }

    /** A value sent as text, later a correction of it, then one more result for the same member. */
    void malformedResult() {
        send(UNLUCKY, observation("obs-tsh", 1, UNLUCKY, TSH, "\"<0.01\""));
        results(6);
        send(UNLUCKY, observation("obs-tsh", 2, UNLUCKY, TSH, "0.01"));
        send(UNLUCKY, observation("obs-k", 1, UNLUCKY, TESTS.get(2), "4.1"));
    }

    private static String member(int m) {
        return "M-%04d".formatted(1001 + m);
    }

    private void send(int member, String body) {
        feed.send(member % Feed.PARTITIONS, "LAB-%06d".formatted(++sent), member(member), body);
    }

    private static String observation(String id, int version, int member, Test t, String value) {
        return ("{\"resourceType\":\"Observation\",\"id\":\"%s\",\"meta\":{\"versionId\":\"%d\",\"lastUpdated\":\"%s\"},\"status\":\"%s\","
                + "\"code\":{\"coding\":[{\"system\":\"http://loinc.org\",\"code\":\"%s\",\"display\":\"%s\"}]},"
                + "\"subject\":{\"reference\":\"Patient/%s\"},\"effectiveDateTime\":\"%s\","
                + "\"valueQuantity\":{\"value\":%s,\"unit\":\"%s\"}}")
                .formatted(id, version, Instant.now(), version > 1 ? "amended" : "final", t.code(), t.name(), member(member),
                        Instant.now().truncatedTo(java.time.temporal.ChronoUnit.SECONDS), value, t.unit());
    }
}
