import os
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session


@lru_cache(maxsize=1)
def engine():
    value = os.getenv("LEDGERHEART_DATABASE_URL")
    if not value:
        raise HTTPException(503, "Company database is not configured")
    url = make_url(value)
    if url.get_backend_name() != "postgresql":
        raise ValueError("Company persistence requires PostgreSQL")
    return create_engine(url.set(drivername="postgresql+psycopg"), pool_pre_ping=True)


def database():
    with Session(engine()) as db, db.begin():
        yield db
