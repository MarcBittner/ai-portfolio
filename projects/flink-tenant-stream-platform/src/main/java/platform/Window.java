package platform;

import java.io.Serializable;

public class Window implements Serializable {
    public String show;
    public long end;
    public long events;
    public double total;
    public double max;

    public Window() {}

    public Window(String show, long end, long events, double total, double max) {
        this.show = show;
        this.end = end;
        this.events = events;
        this.total = total;
        this.max = max;
    }

    public String key() {
        return String.format("%s@%09d", show, end);
    }

    public String value() {
        return events + "/" + total + "/" + max;
    }
}
