package stall;

import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;
import org.springframework.stereotype.Component;

/** Lets two runs work at a time, so that one visitor's load does not bend the timing of another's. */
@Component
class Gate {

  static class Full extends RuntimeException {
    Full() {
      super("Other visitors are running their load right now. Try again in a few seconds.");
    }
  }

  private static final int QUEUE = 12;
  private final Semaphore turns;
  private final int patienceMs;

  Gate() {
    this(2, 20_000);
  }

  Gate(int atOnce, int patienceMs) {
    this.turns = new Semaphore(atOnce, true);
    this.patienceMs = patienceMs;
  }

  <T> T pass(Supplier<T> work) {
    boolean in = false;
    try {
      in = turns.getQueueLength() < QUEUE && turns.tryAcquire(patienceMs, TimeUnit.MILLISECONDS);
      if (!in) {
        throw new Full();
      }
      return work.get();
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
      throw new Full();
    } finally {
      if (in) {
        turns.release();
      }
    }
  }
}
