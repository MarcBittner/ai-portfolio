package dev.loaddesk;

import java.util.ArrayList;
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** Replays a launch-day sample through the log and into PostgreSQL, and counts what arrived. */
@Component
public class Ingest {
    static final int SENT = 3000;
    static final int BROKEN = 3;
    private static final int DEVICES = 300;

    private final JdbcTemplate db;
    private final EventLogs logs;

    Ingest(JdbcTemplate db, EventLogs logs) {
        this.db = db;
        this.logs = logs;
    }

    record Counts(int redelivered, int stored, int duplicates, int parked, int blocked) {
    }

    Counts run(Design design) {
        String table = design.skipDuplicates() ? "reading_keyed" : "reading_plain";
        String insert = "insert into " + table + " (device_id, seq, value) values (?, ?, ?)"
                + (design.skipDuplicates() ? " on conflict do nothing" : "");
        db.execute("truncate reading_keyed, reading_plain, dead_letter");
        try (EventLog log = logs.open(design.partitions())) {
            for (int i = 0; i < SENT; i++) {
                String device = "d" + (i % DEVICES);
                boolean broken = i % (SENT / BROKEN) == 500;
                String payload = broken ? device + ",??,firmware-garbage" : device + "," + (i / DEVICES) + "," + (i % 97);
                log.send((i % DEVICES) % design.partitions(), device, payload);
            }
            log.flush();

            int redelivered = 0;
            for (int partition = 0; partition < design.partitions(); partition++) {
                boolean restarted = false;
                boolean stuck = false;
                List<String> batch;
                while (!stuck && !(batch = log.poll(partition, design.batchSize())).isEmpty()) {
                    List<Object[]> rows = new ArrayList<>();
                    for (String payload : batch) {
                        Object[] row = parse(payload);
                        if (row != null) {
                            rows.add(row);
                        } else if (design.deadLetter()) {
                            db.update("insert into dead_letter (payload) values (?)", payload);
                        } else {
                            stuck = true;
                            break;
                        }
                    }
                    db.batchUpdate(insert, rows);
                    if (stuck) break;
                    if (!restarted) {
                        // The consumer dies after writing and before committing, once per partition.
                        restarted = true;
                        redelivered += batch.size();
                        log.restart(partition);
                    } else {
                        log.commit(partition);
                    }
                }
            }
            int stored = count("select count(*) from (select distinct device_id, seq from " + table + ") r");
            int duplicates = count("select count(*) from " + table) - stored;
            int parked = count("select count(distinct payload) from dead_letter");
            return new Counts(redelivered, stored, duplicates, parked, SENT - BROKEN - stored);
        }
    }

    private int count(String sql) {
        Integer n = db.queryForObject(sql, Integer.class);
        return n == null ? 0 : n;
    }

    static Object[] parse(String payload) {
        String[] parts = payload.split(",");
        try {
            return new Object[] {parts[0], Integer.parseInt(parts[1]), Integer.parseInt(parts[2])};
        } catch (NumberFormatException e) {
            return null;
        }
    }
}
