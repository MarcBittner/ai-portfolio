from clinic.settings import DATABASE_URL, DB_POOL_SIZE
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

engine = create_engine(DATABASE_URL, pool_size=DB_POOL_SIZE, max_overflow=0)
SessionLocal = sessionmaker(engine, expire_on_commit=False)


def get_session():
    with SessionLocal() as session:
        yield session
