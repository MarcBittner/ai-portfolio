package stall.lab;

import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

/** The same order approval, written the ways a team finds and fixes it. Spring proxies each class. */
final class Services {

  /** The application's own work inside the transaction. Long enough for all requests of one load to overlap. */
  static final int WORK_MS = 60;

  private Services() {}

  interface Approval {
    void approve(int id);
  }

  /** A blocked customer: the approval is refused and its transaction rolls back. */
  static class Refused extends RuntimeException {
    Refused() {
      super("The customer is blocked", null, false, false);
    }
  }

  static class CheckInside implements Approval {
    private final OrderStore store;
    private final CreditClient credit;

    CheckInside(OrderStore store, CreditClient credit) {
      this.store = store;
      this.credit = credit;
    }

    @Override
    @Transactional
    public void approve(int id) {
      Order order = store.lock(id);
      store.decide(id, credit.check(order));
    }
  }

  static class CheckOutside implements Approval {
    private final OrderStore store;
    private final CreditClient credit;

    CheckOutside(OrderStore store, CreditClient credit) {
      this.store = store;
      this.credit = credit;
    }

    @Override
    public void approve(int id) {
      Order order = store.read(id);
      store.decide(id, credit.check(order));
    }
  }

  static class CheckOutsideAndCompare implements Approval {
    private static final int TRIES = 3;
    private final OrderStore store;
    private final CreditClient credit;

    CheckOutsideAndCompare(OrderStore store, CreditClient credit) {
      this.store = store;
      this.credit = credit;
    }

    @Override
    public void approve(int id) {
      for (int i = 0; i < TRIES; i++) {
        Order order = store.read(id);
        if (store.decideUnchanged(order, credit.check(order))) {
          return;
        }
      }
      throw new IllegalStateException("The order kept changing");
    }
  }

  static class Audit {
    private final OrderStore store;

    Audit(OrderStore store) {
      this.store = store;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeInOwnTransaction(int id) {
      store.audit(id);
    }

    @Transactional
    public void write(int id) {
      store.audit(id);
    }
  }

  /** Decides in one transaction. The audit row is written inside it, by whatever is handed in. */
  static class AuditInside implements Approval {
    private final OrderStore store;
    private final java.util.function.IntConsumer audit;

    AuditInside(OrderStore store, java.util.function.IntConsumer audit) {
      this.store = store;
      this.audit = audit;
    }

    @Override
    @Transactional
    public void approve(int id) {
      Order order = store.lock(id);
      priceOrder();
      audit.accept(id);
      if (order.blocked()) {
        throw new Refused();
      }
      store.decide(id, true);
    }
  }

  static class AuditAfter implements Approval {
    private final Approval inTransaction;
    private final Audit audit;

    AuditAfter(Approval inTransaction, Audit audit) {
      this.inTransaction = inTransaction;
      this.audit = audit;
    }

    @Override
    public void approve(int id) {
      try {
        inTransaction.approve(id);
      } finally {
        audit.write(id);
      }
    }
  }

  private static void priceOrder() {
    try {
      Thread.sleep(WORK_MS);
    } catch (InterruptedException e) {
      Thread.currentThread().interrupt();
      throw new IllegalStateException(e);
    }
  }
}
