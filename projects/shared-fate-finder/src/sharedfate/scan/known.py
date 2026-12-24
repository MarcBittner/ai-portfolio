"""What the scanner knows about libraries. Everything here is a fact about a library's documented default."""

import re

HTTP = {"get", "post", "put", "patch", "delete", "head", "options", "request", "send", "stream", "build_request"}

HOPS = {
    "fastapi.concurrency.run_in_threadpool", "starlette.concurrency.run_in_threadpool",
    "asyncio.to_thread", "anyio.to_thread.run_sync",
}

# Objects whose every method talks to another system. Value: does the call block the thread that makes it?
CLIENTS = {
    "requests.Session": True, "requests.session": True, "httpx.Client": True, "httpx.AsyncClient": False,
    "aiohttp.ClientSession": False, "boto3.client": True, "boto3.resource": True, "smtplib.SMTP": True,
    "smtplib.SMTP_SSL": True, "urllib3.PoolManager": True, "openai.OpenAI": True, "openai.AsyncOpenAI": False,
    "anthropic.Anthropic": True, "anthropic.AsyncAnthropic": False, "zeep.Client": True, "twilio.rest.Client": True,
    "http.client.HTTPSConnection": True, "http.client.HTTPConnection": True,
}
HTTP_ONLY = {"requests.Session", "requests.session", "httpx.Client", "httpx.AsyncClient", "aiohttp.ClientSession"}

# Libraries that wait for ever unless a limit is given. The others have a default (httpx: 5 seconds between bytes).
NO_DEFAULT_LIMIT = ("requests.", "urllib.request.", "smtplib.", "http.client.")

BLOCKING = {
    "time.sleep": "sleeps", "subprocess.run": "waits for a program", "subprocess.call": "waits for a program",
    "subprocess.check_call": "waits for a program", "subprocess.check_output": "waits for a program",
    "os.system": "waits for a program", "psycopg.connect": "waits for the database",
    "psycopg2.connect": "waits for the database",
}
BLOCKING_CLIENTS = {"redis.Redis", "redis.StrictRedis", "redis.from_url", "pymongo.MongoClient"}

SESSION_TYPES = {"sqlalchemy.orm.Session": True, "sqlmodel.Session": True, "sqlalchemy.orm.session.Session": True,
                 "sqlalchemy.ext.asyncio.AsyncSession": False}
SESSION_MAKERS = {"sqlalchemy.orm.sessionmaker": True, "sqlalchemy.orm.scoped_session": True,
                  "sqlalchemy.ext.asyncio.async_sessionmaker": False}
ENGINES = {"sqlalchemy.create_engine": True, "sqlmodel.create_engine": True, "sqlalchemy.engine.create_engine": True,
           "sqlalchemy.ext.asyncio.create_async_engine": False}
SESSION_TAKES = {"execute", "scalar", "scalars", "get", "get_one", "query", "exec", "flush", "refresh", "merge",
                 "stream", "stream_scalars", "connection", "bulk_save_objects", "bulk_insert_mappings"}
SESSION_GIVES_BACK = {"commit", "rollback", "close", "aclose", "remove", "invalidate"}

JUDGED = {
    "fastapi", "starlette", "pydantic", "pydantic_settings", "sqlalchemy", "sqlmodel", "alembic", "anyio", "httpx",
    "requests", "aiohttp", "boto3", "openai", "anthropic", "zeep", "twilio", "urllib3", "redis", "pymongo", "psycopg",
    "psycopg2", "typing_extensions", "dotenv", "jose", "jwt", "structlog", "prometheus_client", "uvicorn",
}

LOCKS_TABLE = re.compile(
    r"\b(?:ALTER\s+TABLE|DROP\s+TABLE|TRUNCATE(?:\s+TABLE)?|LOCK\s+TABLE|VACUUM\s+FULL|"
    r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?!CONCURRENTLY)(?:IF\s+NOT\s+EXISTS\s+)?\S+\s+ON(?:\s+ONLY)?)"
    r"\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?[\"']?([A-Za-z_][\w.]*)", re.IGNORECASE)
ALEMBIC_LOCKS = {"add_column", "drop_column", "alter_column", "drop_table", "create_foreign_key", "drop_constraint",
                 "create_check_constraint", "create_unique_constraint", "create_primary_key", "batch_alter_table"}
SQL_TABLE = re.compile(r"\b(?:FROM|JOIN|INTO|UPDATE)\s+[\"']?([A-Za-z_][\w.]*)", re.IGNORECASE)
