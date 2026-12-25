import os

from . import db, engine, model

PATIENTS = {"north": 12000, "east": 4000}
STOPPED_AFTER = 36

CUSTOMER_REPORT = {"north": ("north_reports.high_risk_worklist", "north_app.patient_score"),
                   "east": ("east_reports.outreach_list", "east_app.patient_score_2_7")}


def reset() -> None:
    scale = float(os.environ.get("UPGRADER_SCALE", "1"))
    with db.connect() as conn:
        for env, patients in PATIENTS.items():
            _customer(conn, env, int(patients * scale))
    for env in PATIENTS:
        with db.product(env) as conn:
            _install_old_release(conn, env)
        with db.connect() as conn:
            view, source = CUSTOMER_REPORT[env]
            conn.execute(f"CREATE VIEW {view} AS SELECT patient_id, score FROM {source} WHERE score >= 0.6")
    with db.connect() as conn:
        conn.execute("REVOKE CREATE ON SCHEMA east_app FROM product_east")
    _stop_part_way("north")


def _customer(conn, env: str, patients: int) -> None:
    role = f"product_{env}"
    conn.execute(f"""
        DROP SCHEMA IF EXISTS {env}_reports, {env}_app, {env}_data CASCADE;
        DO $$ BEGIN CREATE ROLE {role} NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
        CREATE SCHEMA {env}_data; CREATE SCHEMA {env}_reports; CREATE SCHEMA {env}_app;
        CREATE TABLE {env}_data.patient (patient_id int PRIMARY KEY);
        CREATE TABLE {env}_data.record (record_id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY, patient_id int NOT NULL,
          kind text NOT NULL, value float8 NOT NULL, taken_on date NOT NULL);
        CREATE TABLE {env}_data.nightly_load (night int GENERATED ALWAYS AS IDENTITY, landed timestamptz DEFAULT now());
        GRANT USAGE ON SCHEMA {env}_data TO {role};
        GRANT SELECT ON {env}_data.patient, {env}_data.record TO {role};
        GRANT USAGE, CREATE ON SCHEMA {env}_app TO {role};
    """)
    conn.execute(f"INSERT INTO {env}_data.patient SELECT generate_series(1, %s)", (patients,))
    conn.execute(f"""
        INSERT INTO {env}_data.record (patient_id, kind, value, taken_on)
        SELECT p, (ARRAY['encounter', 'lab', 'lab', 'note', 'imaging'])[1 + ((h >> 24) & 1023) %% 5],
               (h & 1023) / 1024.0, %s::date - ((h >> 10) & 1023)::int
        FROM generate_series(1, %s) p, generate_series(1, 4 + (hashtext(p::text) & 7)) i,
             LATERAL (SELECT hashtextextended(p || ':' || i, 28) AS h) x
        ORDER BY p, i""", (model.AS_OF, patients))
    conn.execute(f"CREATE INDEX ON {env}_data.record (patient_id)")
    conn.execute(f"ANALYZE {env}_data.patient, {env}_data.record")


def _install_old_release(conn, env: str) -> None:
    app, old = f"{env}_app", engine.score_table(env, engine.OLD)
    conn.execute(f"""
        CREATE TABLE {old} (patient_id int PRIMARY KEY, score float8 NOT NULL, records_read int NOT NULL,
          fingerprint bigint NOT NULL);
        CREATE TABLE {app}.install (release text NOT NULL);
        INSERT INTO {app}.install VALUES ('{engine.OLD}');
        CREATE TABLE {app}.upgrade (only_one bool PRIMARY KEY DEFAULT true CHECK (only_one), batch_size int NOT NULL,
          batches_done int NOT NULL DEFAULT 0, completed bool NOT NULL DEFAULT false, finding jsonb, error text);
        CREATE TABLE {app}.upgrade_log (id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
          at timestamptz NOT NULL DEFAULT clock_timestamp(), who text NOT NULL, what text NOT NULL);
        CREATE VIEW {app}.patient_score AS SELECT patient_id, score, '{engine.OLD}'::text AS release FROM {old};
    """)
    engine.build_all(conn, env, engine.OLD)


def _stop_part_way(env: str) -> None:
    with db.product(env) as conn:
        engine.prepare(conn, env)
        engine.log(conn, env, "worker", "Started at batch 1.")
        for _ in range(STOPPED_AFTER):
            engine.run_batch(conn, env)
        engine.log(conn, env, "worker", f"Host lost during batch {STOPPED_AFTER + 1}. The open batch was rolled back.")
    engine.land_load(env)
    with db.connect() as conn:
        conn.execute(f"UPDATE {env}_app.upgrade_log SET at = now() - (5 - id) * interval '47 minutes'")
