package labfeed;

import java.security.SecureRandom;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/**
 * At most three pipelines at once, because each has its own consumer process. One of them is prepared
 * ahead, so that a new visitor finds an incident already under way.
 */
final class Incidents {
    static final int MOST = 3;
    private static final long PREPARED_REPLACED_AFTER_SECONDS = 360;
    private static final long MAY_BE_REPLACED_AFTER_SECONDS = 20;
    private static final long CLOSED_AFTER_SECONDS = 180;

    private final String bootstrap;
    private final String database;
    private final SecureRandom random = new SecureRandom();
    private final Map<String, Incident> visitors = new LinkedHashMap<>();
    private final ScheduledExecutorService housekeeping = Executors.newSingleThreadScheduledExecutor(r -> {
        Thread t = new Thread(r, "housekeeping");
        t.setDaemon(true);
        return t;
    });
    private Incident prepared;

    Incidents(String bootstrap, String database) {
        this.bootstrap = bootstrap;
        this.database = database;
    }

    void start() {
        housekeeping.scheduleWithFixedDelay(this::tidy, 0, 1, TimeUnit.SECONDS);
    }

    private synchronized void tidy() {
        visitors.values().removeIf(i -> {
            boolean gone = i.idleSeconds() > CLOSED_AFTER_SECONDS;
            if (gone) {
                i.close();
            }
            return gone;
        });
        if (prepared != null && (prepared.failed() || prepared.ageSeconds() > PREPARED_REPLACED_AFTER_SECONDS)) {
            prepared.close();
            prepared = null;
        }
        if (prepared == null && visitors.size() < MOST - 1) {
            prepared = create(Incident.Fault.BAD_RECORD);
        }
    }

    private Incident create(Incident.Fault fault) {
        byte[] id = new byte[8];
        random.nextBytes(id);
        Incident incident = new Incident(HexFormat.of().formatHex(id), fault, bootstrap, database);
        incident.start();
        return incident;
    }

    /** A new incident in place of the visitor's previous one, or null when all places are taken. */
    synchronized String open(Incident.Fault fault, String previous) {
        Incident old = previous == null ? null : visitors.remove(previous);
        if (old != null) {
            old.close();
        }
        Incident incident;
        if (fault == Incident.Fault.BAD_RECORD && prepared != null) {
            incident = prepared;
            prepared = null;
            incident.touch();
        } else {
            if (!makeRoom()) {
                return null;
            }
            incident = create(fault);
        }
        visitors.put(incident.session, incident);
        return incident.session;
    }

    private boolean makeRoom() {
        if (visitors.size() + (prepared == null ? 0 : 1) < MOST) {
            return true;
        }
        var idle = visitors.values().stream().filter(i -> i.idleSeconds() >= MAY_BE_REPLACED_AFTER_SECONDS)
                .findFirst().orElse(null);
        if (idle != null) {
            visitors.remove(idle.session);
            idle.close();
            return true;
        }
        if (prepared != null) {
            prepared.close();
            prepared = null;
            return true;
        }
        return false;
    }

    synchronized Incident find(String session) {
        return visitors.get(session);
    }

    synchronized void closeAll() {
        housekeeping.shutdown();
        visitors.values().forEach(Incident::awaitClosed);
        visitors.clear();
        if (prepared != null) {
            prepared.awaitClosed();
            prepared = null;
        }
    }
}
