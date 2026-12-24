import os

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql+psycopg://app@/postgres?host=/tmp")
DB_POOL_SIZE = int(os.environ.get("DB_POOL_SIZE", "5"))
SIGNING_KEY = os.environ.get("CLINIC_SIGNING_KEY", "lab-only")

INSURER_URL = os.environ.get("INSURER_URL", "http://insurer.internal")
BANK_URL = os.environ.get("BANK_URL", "http://bank.internal")
WRITER_URL = os.environ.get("WRITER_URL", "http://language-model.internal")
TEXT_SENDER_URL = os.environ.get("TEXT_SENDER_URL", "http://text-sender.internal")
PLACES_URL = os.environ.get("PLACES_URL", "http://places.internal")
