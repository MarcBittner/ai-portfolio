package desk;

import java.util.*;

/** Monte Carlo over each pod's past weekly throughput, one queue per pod, cross-pod waits included. */
final class Forecast {
    static final int TRIALS = 4000;

    record Item(String id, String pod, int rank, int points, List<String> needs) {}

    record Outcome(Map<String, Double> chance, Map<String, Integer> likelyWeek, double releaseChance) {}

    static Outcome run(List<Item> items, Map<String, int[]> history, int weeks) {
        List<Item> order = order(items);
        Map<String, double[]> finishes = new HashMap<>();
        order.forEach(i -> finishes.put(i.id(), new double[TRIALS]));
        int onTime = 0;
        Random random = new Random(7);
        for (int t = 0; t < TRIALS; t++) {
            Map<String, Deque<Double>> samples = new HashMap<>();
            Map<String, Double> clock = new HashMap<>();
            boolean all = true;
            for (Item item : order) {
                double start = clock.getOrDefault(item.pod(), 0.0);
                for (String need : item.needs()) {
                    if (finishes.containsKey(need)) start = Math.max(start, finishes.get(need)[t]);
                }
                double end = burn(start, item.points(), history.get(item.pod()),
                        samples.computeIfAbsent(item.pod(), k -> new ArrayDeque<>()), random);
                clock.put(item.pod(), end);
                finishes.get(item.id())[t] = end;
                all &= end <= weeks;
            }
            if (all) onTime++;
        }
        Map<String, Double> chance = new HashMap<>();
        Map<String, Integer> likely = new HashMap<>();
        finishes.forEach((id, ends) -> {
            chance.put(id, Arrays.stream(ends).filter(e -> e <= weeks).count() / (double) TRIALS);
            double[] sorted = ends.clone();
            Arrays.sort(sorted);
            likely.put(id, (int) Math.ceil(sorted[(int) (TRIALS * 0.85)]));
        });
        return new Outcome(chance, likely, onTime / (double) TRIALS);
    }

    /** A week's throughput is drawn once per pod, so two items sharing a week share its capacity. */
    private static double burn(double start, int points, int[] history, Deque<Double> drawn, Random random) {
        double at = start;
        double left = points;
        List<Double> weeks = new ArrayList<>(drawn);
        while (true) {
            int week = (int) at;
            while (weeks.size() <= week) {
                double value = history[random.nextInt(history.length)];
                weeks.add(value);
                drawn.add(value);
            }
            double capacity = weeks.get(week) * (week + 1 - at);
            if (capacity >= left) return at + left / weeks.get(week);
            left -= capacity;
            at = week + 1;
        }
    }

    private static List<Item> order(List<Item> items) {
        List<Item> waiting = new ArrayList<>(items);
        waiting.sort(Comparator.comparingInt(Item::rank).thenComparing(Item::id));
        Set<String> present = new HashSet<>();
        items.forEach(i -> present.add(i.id()));
        List<Item> done = new ArrayList<>();
        Set<String> placed = new HashSet<>();
        while (!waiting.isEmpty()) {
            Item next = waiting.stream()
                    .filter(i -> i.needs().stream().allMatch(n -> !present.contains(n) || placed.contains(n)))
                    .filter(i -> waiting.stream().noneMatch(o -> o.pod().equals(i.pod()) && o.rank() < i.rank()))
                    .findFirst()
                    .orElseThrow(() -> new IllegalStateException("circular dependency"));
            waiting.remove(next);
            placed.add(next.id());
            done.add(next);
        }
        return done;
    }
}
