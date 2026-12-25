import os
import sys
import time

import psycopg

from . import db, engine


def main(env: str) -> int:
    # Batches this small finish in milliseconds. The pause makes them slow enough to watch and to kill half-way.
    pause = float(os.environ.get("UPGRADER_BATCH_PAUSE", "0.6"))
    with db.product(env) as conn:
        if not engine.claim(conn, env):
            return 3
        try:
            engine.log(conn, env, "worker", f"Started at batch {engine.upgrade_row(conn, env)['batches_done'] + 1}.")
            conn.commit()
            while engine.run_batch(conn, env, half_way=lambda: time.sleep(pause)):
                pass
            engine.log(conn, env, "worker", "Last batch built.")
        except psycopg.Error as error:
            conn.rollback()
            reason = str(error).splitlines()[0]
            conn.execute(f"UPDATE {env}_app.upgrade SET error = %s", (reason,))
            engine.log(conn, env, "worker", f"Stopped: {reason}. The open batch was rolled back.")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
