-- One row for each task and night, with how long the task usually takes.
WITH tries AS (
    SELECT unnest(from_json(?::JSON, '[{"night": "DATE", "task": "VARCHAR", "try": "INTEGER", "retries": "INTEGER",
                                        "state": "VARCHAR", "start": "TIMESTAMP", "end": "TIMESTAMP"}]'), recursive := true)
),
nights AS (
    SELECT night, task,
           min("start") AS started,
           max("end") AS ended,
           arg_max(state, "try") AS state,
           count(*) FILTER (WHERE state = 'failed') AS failures,
           -- Clearing a task by hand raises max_tries, so the smallest value is the one the DAG was written with.
           min(retries) AS retries
    FROM tries
    GROUP BY night, task
),
usual AS (
    SELECT task,
           median(epoch(ended - started) / 60) FILTER (WHERE failures = 0) AS clean,
           median(epoch(ended - started) / 60) AS any_night
    FROM nights
    WHERE state = 'success'
    GROUP BY task
)
SELECT night, task, started, ended, state, failures,
       failures > retries AS broke,
       epoch(ended - started) / 60 AS minutes,
       coalesce(clean, any_night) AS usual_minutes
FROM nights LEFT JOIN usual USING (task)
ORDER BY night, started, task
