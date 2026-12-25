import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

from database.seed import install_catalog
from services.grading import expire

DB = Path(__file__).resolve().parents[1] / "quizspace.sqlite3"
SCHEMA = Path(__file__).with_name("schema.sql")


@contextmanager
def connection():
    db = sqlite3.connect(DB, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def initialize():
    with connection() as db:
        db.executescript(SCHEMA.read_text(encoding="utf-8"))
        db.execute("BEGIN IMMEDIATE")
        if db.execute("PRAGMA user_version").fetchone()[0] < 2:
            install_catalog(db)
            db.execute("PRAGMA user_version = 2")
        expire(db, time.time())
