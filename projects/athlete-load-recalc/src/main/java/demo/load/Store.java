package demo.load;

import java.time.LocalDate;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

/** Schema and invented sample data. */
@Component
public class Store {
    public static final LocalDate TODAY = LocalDate.of(2026, 3, 1);
    public static final int HISTORY_DAYS = 180;
    public static final int PER_SQUAD = 40;

    final ReadWriteLock resetLock = new ReentrantReadWriteLock(true);
    private final JdbcTemplate db;

    Store(JdbcTemplate db) {
        this.db = db;
        reset();
    }

    public void reset() {
        resetLock.writeLock().lock();
        try {
            db.execute(SCHEMA);
            db.update("""
                INSERT INTO athlete (id, name, squad)
                SELECT n, (ARRAY['A.','B.','C.','D.','E.','J.','K.','M.','R.','S.'])[1 + n % 10] || ' ' ||
                       (ARRAY['Ahmed','Brooks','Castillo','Dubois','Eze','Fischer','Grant','Haddad','Ito','Jansen','Kowalski','Larsen','Mbeki'])[1 + n % 13] || ' ' || n,
                       (ARRAY['First team','Academy','Sprint group','Selection course'])[1 + (n - 1) / ?]
                FROM generate_series(1, 4 * ?) n""", PER_SQUAD, PER_SQUAD);
            // Three form layouts, as years of releases leave behind, plus a few entries nobody can read.
            db.update("""
                INSERT INTO session_record (athlete_id, recorded_on, form_xml)
                SELECT a.id, ?::date - d,
                  CASE WHEN h % 997 = 0 THEN '<form v="1"><mins>90</mins><effort>hard</effort></form>'
                       WHEN d > 120 THEN '<form v="1"><mins>' || m || '</mins><effort>' || e || '</effort></form>'
                       WHEN d > 60 THEN '<form v="2"><duration unit="min">' || m || '</duration><rpe>' || e || ',5</rpe></form>'
                       ELSE '<form v="3"><type>field</type><duration>' || m || '</duration><rpe>' || e || '</rpe></form>' END
                FROM athlete a CROSS JOIN generate_series(0, ? - 1) d
                CROSS JOIN LATERAL (SELECT abs(hashint4(a.id * 1000 + d)::bigint) AS h) x
                CROSS JOIN LATERAL (SELECT 40 + h % 60 + CASE WHEN d < 7 AND a.id % 9 = 0 THEN 70 ELSE 0 END AS m,
                                           2 + h / 61 % 7 AS e) y""", TODAY, HISTORY_DAYS);
            db.execute("ANALYZE");
        } finally {
            resetLock.writeLock().unlock();
        }
    }

    private static final String SCHEMA = """
        DROP TABLE IF EXISTS recalc_job, athlete_load, session_record, athlete;
        CREATE TABLE athlete (id int PRIMARY KEY, name text NOT NULL, squad text NOT NULL, data_version bigint NOT NULL DEFAULT 1);
        CREATE TABLE session_record (
          id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          athlete_id int NOT NULL REFERENCES athlete,
          recorded_on date NOT NULL,
          form_xml text NOT NULL,
          load_au numeric,
          migrated boolean NOT NULL DEFAULT false,
          migrate_error text);
        CREATE INDEX ON session_record (athlete_id, recorded_on);
        CREATE INDEX ON session_record (id) WHERE NOT migrated;
        CREATE TABLE athlete_load (athlete_id int PRIMARY KEY REFERENCES athlete, acute numeric NOT NULL, chronic numeric NOT NULL,
          data_version bigint NOT NULL, computed_at timestamptz NOT NULL DEFAULT now());
        CREATE TABLE recalc_job (
          id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          athlete_id int NOT NULL REFERENCES athlete,
          state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','running','done','failed')),
          attempts int NOT NULL DEFAULT 0,
          run_after timestamptz NOT NULL DEFAULT now(),
          locked_at timestamptz,
          last_error text);
        CREATE UNIQUE INDEX one_waiting_job_per_athlete ON recalc_job (athlete_id) WHERE state = 'queued';
        CREATE OR REPLACE FUNCTION unmigrate_on_old_write() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF NEW.form_xml IS DISTINCT FROM OLD.form_xml AND NEW.load_au IS NOT DISTINCT FROM OLD.load_au THEN
            NEW.migrated := false; NEW.load_au := NULL; NEW.migrate_error := NULL;
          END IF;
          RETURN NEW;
        END $$;
        CREATE TRIGGER old_writers_stay_safe BEFORE UPDATE OF form_xml ON session_record
          FOR EACH ROW EXECUTE FUNCTION unmigrate_on_old_write();
        """;
}
