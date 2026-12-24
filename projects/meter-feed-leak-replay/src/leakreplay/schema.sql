-- Raw messages are kept exactly as they arrived. Everything else is a view over them, so registering a
-- device and reading the views again is a full replay: nothing derived has to be patched.
CREATE TABLE raw_reading (
    seq      INTEGER PRIMARY KEY,   -- arrival order
    meter_id TEXT    NOT NULL,
    serial   TEXT    NOT NULL,
    ts       INTEGER NOT NULL,      -- UTC seconds
    counter  INTEGER NOT NULL CHECK (counter BETWEEN 0 AND 65535)
);

CREATE TABLE device (
    meter_id         TEXT NOT NULL,
    serial           TEXT NOT NULL,
    litres_per_pulse REAL NOT NULL CHECK (litres_per_pulse > 0),
    PRIMARY KEY (meter_id, serial)
);

CREATE VIEW late_arrival AS
SELECT seq FROM (
    SELECT seq, ts, MAX(ts) OVER (PARTITION BY meter_id ORDER BY seq
                                  ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS newest
    FROM raw_reading
) WHERE ts < newest;

-- One row per device and instant. A resend collapses; two different values for one instant do not.
CREATE VIEW keyed AS
SELECT meter_id, serial, ts, MIN(counter) AS counter, COUNT(*) AS copies, COUNT(DISTINCT counter) AS variants
FROM raw_reading GROUP BY meter_id, serial, ts;

-- A register only climbs. A value that leaves the line and comes straight back is a bad sample.
CREATE VIEW judged AS
SELECT meter_id, serial, ts, counter, litres_per_pulse,
       COALESCE((counter > before AND after < counter AND after >= before)
             OR (counter < before AND after >= before), 0) AS spike
FROM (
    SELECT k.meter_id, k.serial, k.ts, k.counter, d.litres_per_pulse,
           LAG(k.counter)  OVER w AS before,
           LEAD(k.counter) OVER w AS after
    FROM keyed k JOIN device d USING (meter_id, serial)   -- unregistered serials never get a pulse factor
    WHERE k.variants = 1
    WINDOW w AS (PARTITION BY k.meter_id, k.serial ORDER BY k.ts)
);

-- The register is 16 bit. A drop from near the top to near the bottom is a rollover; any other drop is a
-- device reboot, where only the pulses since the restart are known.
CREATE VIEW step AS
SELECT meter_id, serial, prev_ts AS start, ts AS finish,
       CASE WHEN counter >= before THEN counter - before
            WHEN before >= 58982 AND counter < 6554 THEN counter + 65536 - before
            ELSE counter END * litres_per_pulse AS litres,
       CASE WHEN counter >= before THEN 'ok'
            WHEN before >= 58982 AND counter < 6554 THEN 'rollover'
            ELSE 'reset' END AS kind
FROM (
    SELECT meter_id, serial, ts, counter, litres_per_pulse,
           LAG(counter) OVER w AS before, LAG(ts) OVER w AS prev_ts
    FROM judged WHERE spike = 0
    WINDOW w AS (PARTITION BY meter_id, serial ORDER BY ts)
) WHERE before IS NOT NULL;
