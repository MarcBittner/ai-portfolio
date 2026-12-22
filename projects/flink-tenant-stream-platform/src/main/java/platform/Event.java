package platform;

import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;
import java.util.Random;

/** Flink POJO: needs public fields and a no-arg constructor. */
public class Event implements Serializable {
    public int id;
    public String show;
    public long ts;
    public double amount;

    public Event() {}

    public Event(int id, String show, long ts, double amount) {
        this.id = id;
        this.show = show;
        this.ts = ts;
        this.amount = amount;
    }

    /** Seeded, in arrival order: most events up to 4 s out of order, about 2% delayed 8 to 30 s. */
    public static List<Event> log(long seed, int count) {
        Random r = new Random(seed);
        List<long[]> order = new ArrayList<>();
        List<Event> events = new ArrayList<>();
        for (int i = 0; i < count; i++) {
            long ts = i * 40L;
            long delay = r.nextInt(100) < 2 ? 8000 + r.nextInt(22000) : r.nextInt(4000);
            events.add(new Event(i, "show-" + (1 + r.nextInt(4)), ts, 1 + r.nextInt(200)));
            order.add(new long[] {ts + delay, i});
        }
        order.sort((a, b) -> a[0] != b[0] ? Long.compare(a[0], b[0]) : Long.compare(a[1], b[1]));
        return order.stream().map(o -> events.get((int) o[1])).toList();
    }
}
