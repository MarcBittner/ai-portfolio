"""The long report and the migration that waits behind it, on connections of their own."""

import threading
import time
from collections.abc import Callable

import psycopg
from clinic.migrations import m0007_reminder_channel as migration

RETRY_EVERY = 2.0
LOCK_TIMEOUT_MS = 400


def plain_url(url: str) -> str:
    return url.replace("postgresql+psycopg://", "postgresql://", 1)


def service_url(url: str) -> str:
    scheme, _, rest = url.partition("://")
    return f"postgresql+psycopg://{rest}" if scheme in ("postgres", "postgresql") else url


def undo(url: str) -> None:
    """Back to the schema and the rows before the migration."""
    with psycopg.connect(plain_url(url), application_name="lab-reset") as connection:
        connection.execute("SET lock_timeout = '5s'")
        migration.downgrade(connection)
        connection.execute("DELETE FROM appointments WHERE id > 1000")
        connection.execute("UPDATE claims SET submitted_at = NULL WHERE submitted_at IS NOT NULL")
        connection.execute("UPDATE payouts SET sent_at = NULL WHERE sent_at IS NOT NULL")


def report(url: str, seconds: float, open_: threading.Event) -> None:
    """A long query on the appointments. The sleep stands for its length."""
    with psycopg.connect(plain_url(url), application_name="lab-report") as connection:
        connection.execute("SELECT count(*) FROM appointments")
        open_.set()
        connection.execute("SELECT pg_sleep(%s)", (seconds,))


def migrate(url: str, limited: bool, say: Callable[[str], None], give_up_after: float) -> bool:
    started = time.monotonic()
    with psycopg.connect(plain_url(url), application_name="lab-migration", autocommit=True) as connection:
        if limited:
            connection.execute(f"SET lock_timeout = '{LOCK_TIMEOUT_MS}ms'")
        say(f"asks for the lock{f', for at most {LOCK_TIMEOUT_MS} ms' if limited else ' and waits without a limit'}")
        while time.monotonic() - started < give_up_after:
            try:
                migration.upgrade(connection)
            except psycopg.errors.LockNotAvailable:
                say(f"gives up, the queue clears, next try in {RETRY_EVERY:.0f} s")
                time.sleep(RETRY_EVERY)
                continue
            say("gets the lock and is done")
            return True
    say("did not get through")
    return False
