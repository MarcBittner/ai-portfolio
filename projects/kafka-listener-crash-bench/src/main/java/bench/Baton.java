package bench;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

/** Lets two consumers run one step at a time, in an order given from outside, so each order can be repeated. */
class Baton {
    private final Semaphore[] turn = {new Semaphore(0), new Semaphore(0)};
    private final boolean[] done = new boolean[2];
    private final boolean[] waits = new boolean[2];
    private final boolean[] path;
    final List<Boolean> taken = new ArrayList<>();
    private volatile boolean broken;

    /** path: at the n-th step where both could go on, true means the other one goes. */
    Baton(boolean[] path) {
        this.path = path;
        turn[0].release();
    }

    void start(int me) {
        take(me);
    }

    void gate(int me) {
        int other = 1 - me;
        if (done[other] || waits[other]) {
            return;
        }
        boolean change = taken.size() < path.length && path[taken.size()];
        taken.add(change);
        if (change) {
            pass(me);
        }
    }

    /** The step of this consumer meets a row lock. True: try again now. False: both wait for each other. */
    boolean locked(int me) {
        int other = 1 - me;
        if (done[other] || waits[other]) {
            return false;
        }
        waits[me] = true;
        pass(me);
        waits[me] = false;
        return true;
    }

    /** Called after a commit or a rollback: whoever waits for a lock gets it now, before this one goes on. */
    void unlocked(int me) {
        if (waits[1 - me]) {
            waits[1 - me] = false;
            pass(me);
        }
    }

    void finish(int me) {
        done[me] = true;
        waits[1 - me] = false;
        turn[1 - me].release();
    }

    void breakOff() {
        broken = true;
        turn[0].release();
        turn[1].release();
    }

    private void pass(int me) {
        turn[1 - me].release();
        take(me);
    }

    private void take(int me) {
        try {
            if (!turn[me].tryAcquire(5, TimeUnit.SECONDS) || broken) {
                throw new BadInput("The two consumers did not finish. Shorten the handler.");
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }
}
