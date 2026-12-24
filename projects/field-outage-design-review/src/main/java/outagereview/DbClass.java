package outagereview;

import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.TreeMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Size of an RDS instance class: memory sets the default connection limit, vCPUs scale the write rate. */
public record DbClass(String name, int memoryGib, int vcpus) {
    private static final List<String> SIZES = List.of("micro", "small", "medium", "large", "xlarge", "2xlarge", "4xlarge");
    private static final Pattern NAME = Pattern.compile("db\\.([a-z]+\\d[a-z]*)\\.(\\w+)");
    private static final Map<String, int[]> BURSTABLE = new TreeMap<>(Map.of(
            "micro", new int[] {1, 2}, "small", new int[] {2, 2}, "medium", new int[] {4, 2},
            "large", new int[] {8, 2}, "xlarge", new int[] {16, 4}, "2xlarge", new int[] {32, 8}));
    private static final Map<String, Integer> VCPUS = Map.of("large", 2, "xlarge", 4, "2xlarge", 8, "4xlarge", 16);

    public static Optional<DbClass> of(String name) {
        Matcher m = NAME.matcher(name);
        if (!m.matches()) return Optional.empty();
        String family = m.group(1);
        String size = m.group(2);
        if (family.matches("t3|t4g")) {
            int[] s = BURSTABLE.get(size);
            return Optional.ofNullable(s).map(v -> new DbClass(name, v[0], v[1]));
        }
        Integer vcpus = VCPUS.get(size);
        if (vcpus == null) return Optional.empty();
        if (family.matches("m[5-8][gi]?")) return Optional.of(new DbClass(name, vcpus * 4, vcpus));
        if (family.matches("r[5-8][gi]?")) return Optional.of(new DbClass(name, vcpus * 8, vcpus));
        return Optional.empty();
    }

    /** RDS for PostgreSQL: LEAST(DBInstanceClassMemory / 9531392, 5000). The real memory figure is a little lower. */
    public int defaultMaxConnections() {
        return (int) Math.min((long) memoryGib * (1L << 30) / 9_531_392L, 5000);
    }

    public Optional<DbClass> nextSize() {
        int dot = name.lastIndexOf('.');
        int i = SIZES.indexOf(name.substring(dot + 1));
        return i + 1 >= SIZES.size() ? Optional.empty() : of(name.substring(0, dot + 1) + SIZES.get(i + 1));
    }
}
