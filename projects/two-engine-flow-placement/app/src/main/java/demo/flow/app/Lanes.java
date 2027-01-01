package demo.flow.app;

import demo.flow.engine.Side;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

/**
 * One queue a partner, so that a partner's messages arrive in the order they were sent. A message
 * that is turned back holds its own queue until the corrected one comes; other partners go on.
 */
public final class Lanes {

    public record Held(Inbound message, Reply reply) {
    }

    private static final class Lane {
        private final Deque<Inbound> queue = new ArrayDeque<>();
        private Held held;
        private boolean busy;
    }

    private volatile Router router;
    private final Map<String, Lane> lanes = new ConcurrentHashMap<>();

    public Lanes(Router router) {
        this.router = router;
    }

    /** The queues outlive the router: one started again takes them up. */
    public void resume(Router restarted) {
        this.router = restarted;
    }

    private Lane lane(String partner) {
        return lanes.computeIfAbsent(partner, key -> new Lane());
    }

    /** Takes a message in. The platform it will run on is settled now, not when its turn comes. */
    public void offer(Inbound message) {
        Lane lane = lane(message.partner());
        synchronized (lane) {
            router.claim(message);
            lane.queue.add(message);
        }
    }

    /** Runs the next message of one partner, if there is one that may run. */
    public boolean step(String partner) {
        Lane lane = lane(partner);
        Inbound message;
        synchronized (lane) {
            if (lane.busy || lane.held != null || lane.queue.isEmpty()) {
                return false;
            }
            lane.busy = true;
            message = lane.queue.peek();
        }
        Reply reply = null;
        try {
            reply = router.submit(message);
        } finally {
            synchronized (lane) {
                lane.busy = false;
                if (reply != null && reply.status() == Reply.Status.REJECTED) {
                    lane.held = new Held(message, reply);
                } else if (reply != null) {
                    lane.queue.poll();
                }
            }
        }
        return true;
    }

    public Optional<Held> held(String partner) {
        Lane lane = lane(partner);
        synchronized (lane) {
            return Optional.ofNullable(lane.held);
        }
    }

    public int waiting(String partner) {
        Lane lane = lane(partner);
        synchronized (lane) {
            return lane.queue.size();
        }
    }

    public void repair(String partner, Inbound corrected) {
        Lane lane = lane(partner);
        synchronized (lane) {
            if (lane.held == null) {
                throw new IllegalStateException("Nothing of this partner's is stopped.");
            }
            Side began = lane.held.reply().side();
            router.claimAs(corrected, began);
            lane.queue.poll();
            lane.queue.addFirst(corrected);
            lane.held = null;
        }
    }
}
