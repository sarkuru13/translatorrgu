"""Shared SQLite storage for local translation reviews."""

import sqlite3
from contextlib import closing

from .dataset_loader import DEFAULT_DATA_DIR

REVIEWS_DB = DEFAULT_DATA_DIR / "reviews.sqlite"


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS pairs (
        id INTEGER PRIMARY KEY, english TEXT NOT NULL, galo TEXT NOT NULL,
        origin TEXT NOT NULL, priority INTEGER NOT NULL, reviewed INTEGER DEFAULT 0,
        UNIQUE(english, galo))""")
    return db


def save(path, rows):
    with closing(connect(path)) as db, db:
        for row in rows:
            en, ga = row["english"].strip(), row["galo"].strip()
            if not en or not ga:
                raise ValueError("Both languages are required.")
            db.execute(
                """INSERT INTO pairs(english,galo,origin,priority) VALUES(?,?,?,?)
                        ON CONFLICT(english,galo) DO NOTHING""",
                (en, ga, row["origin"], row["unmatched"]),
            )


def review(path, key, en, ga):
    if not en.strip() or not ga.strip():
        raise ValueError("Both languages are required.")
    with closing(connect(path)) as db, db:
        db.execute(
            "UPDATE pairs SET english=?,galo=?,reviewed=1 WHERE id=?", (en.strip(), ga.strip(), key)
        )


def discard(path, key):
    with closing(connect(path)) as db, db:
        db.execute("DELETE FROM pairs WHERE id=?", (key,))


def records(path, reviewed):
    with closing(connect(path)) as db:
        return [
            dict(r)
            for r in db.execute(
                "SELECT * FROM pairs WHERE reviewed=? ORDER BY priority DESC,id", (int(reviewed),)
            )
        ]


def correct(path, english, target, verified):
    """Save and optionally approve one pair atomically, retaining prior approvals."""
    english, target = english.strip(), target.strip()
    if not english or not target or "[" in target or "]" in target:
        raise ValueError("Enter a complete correction and replace any bracketed words.")
    with closing(connect(path)) as db, db:
        db.execute(
            """INSERT INTO pairs(english,galo,origin,priority,reviewed)
                      VALUES(?,?,'Local correction',0,?)
                      ON CONFLICT(english,galo) DO UPDATE SET reviewed=MAX(reviewed,excluded.reviewed)""",
            (english, target, int(verified)),
        )
        return bool(
            db.execute(
                "SELECT reviewed FROM pairs WHERE english=? AND galo=?", (english, target)
            ).fetchone()[0]
        )
