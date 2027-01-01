package demo.flow.app;

import demo.flow.engine.Side;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/** Which platform each partner's new messages go to. Everyone starts on the older one. */
public final class Switchboard {

    private final Map<String, Side> sides = new ConcurrentHashMap<>();

    public Side sideFor(String partner) {
        return sides.getOrDefault(partner, Side.OLDER);
    }

    public void set(String partner, Side side) {
        sides.put(partner, side);
    }
}
