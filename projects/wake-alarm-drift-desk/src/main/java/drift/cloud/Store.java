package drift.cloud;

import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.function.Function;
import java.util.stream.Collectors;

@Repository
class Store {
    private static final int TRACE_KEPT = 40;

    private final EntityManager em;

    Store(EntityManager em) {
        this.em = em;
    }

    WorldRow world() {
        return em.find(WorldRow.class, 1);
    }

    /** Every change to a device starts here, so a report, a retry and a visitor cannot interleave. */
    DeviceRow lock(String id) {
        DeviceRow d = found(em.find(DeviceRow.class, id), id);
        // A row this transaction has read before would otherwise keep its old values after the wait for the lock.
        em.refresh(d, LockModeType.PESSIMISTIC_WRITE);
        return d;
    }

    DeviceRow device(String id) {
        return found(em.find(DeviceRow.class, id), id);
    }

    private static DeviceRow found(DeviceRow d, String id) {
        if (d == null) {
            throw new NoSuchElementException("No device " + id);
        }
        return d;
    }

    List<DeviceRow> devices() {
        return em.createQuery("from DeviceRow order by id", DeviceRow.class).getResultList();
    }

    Map<String, RoutineRow> savedRoutines() {
        return em.createQuery("select r from RoutineRow r, DeviceRow d where r.deviceId = d.id and r.revision = d.savedRevision", RoutineRow.class)
                .getResultStream().collect(Collectors.toMap(r -> r.deviceId, Function.identity()));
    }

    Map<String, DeliveryRow> deliveries() {
        return em.createQuery("from DeliveryRow", DeliveryRow.class)
                .getResultStream().collect(Collectors.toMap(d -> d.deviceId, Function.identity()));
    }

    RoutineRow routine(String device, long revision) {
        return em.createQuery("from RoutineRow where deviceId = :d and revision = :r", RoutineRow.class)
                .setParameter("d", device).setParameter("r", revision).getSingleResult();
    }

    boolean phoneChangedSince(String device, long revision) {
        return em.createQuery("select count(r) from RoutineRow r where r.deviceId = :d and r.revision > :r and r.source <> :s", Long.class)
                .setParameter("d", device).setParameter("r", revision).setParameter("s", RoutineRow.Source.DEVICE).getSingleResult() > 0;
    }

    DeliveryRow delivery(String device) {
        return em.find(DeliveryRow.class, device);
    }

    List<String> due(long millis) {
        return em.createQuery("select deviceId from DeliveryRow where state in (:q, :s) and nextTryMillis <= :now order by nextTryMillis", String.class)
                .setParameter("q", DeliveryRow.State.QUEUED).setParameter("s", DeliveryRow.State.SENT).setParameter("now", millis).getResultList();
    }

    long activeDeliveries() {
        return em.createQuery("select count(d) from DeliveryRow d where d.state in (:q, :s)", Long.class)
                .setParameter("q", DeliveryRow.State.QUEUED).setParameter("s", DeliveryRow.State.SENT).getSingleResult();
    }

    List<TraceRow> trace(String device) {
        return em.createQuery("from TraceRow where deviceId = :d order by id desc", TraceRow.class)
                .setParameter("d", device).setMaxResults(TRACE_KEPT).getResultList();
    }

    void note(TraceRow row) {
        em.persist(row);
        em.flush();
        List<Long> old = em.createQuery("select id from TraceRow where deviceId = :d order by id desc", Long.class)
                .setParameter("d", row.deviceId).setFirstResult(TRACE_KEPT).getResultList();
        if (!old.isEmpty()) {
            em.createQuery("delete from TraceRow where id in :ids").setParameter("ids", old).executeUpdate();
        }
    }

    void save(Object row) {
        em.persist(row);
    }

    void put(DeviceRow row) {
        em.merge(row);
    }

    void remove(Object row) {
        em.remove(row);
    }

    /** Device rows stay, because somebody may be waiting for the lock on one. put() overwrites them. */
    void clear() {
        em.createQuery("from DeviceRow order by id", DeviceRow.class).setLockMode(LockModeType.PESSIMISTIC_WRITE).getResultList();
        for (String entity : List.of("TraceRow", "DeliveryRow", "RoutineRow")) {
            em.createQuery("delete from " + entity).executeUpdate();
        }
        em.flush();
        em.clear();
    }
}
