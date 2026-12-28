"""Short, run-serialized transactions. No runtime or provider I/O inside them."""

import hashlib
import os
from contextlib import contextmanager
from pathlib import Path

import pymysql
from pymysql.cursors import DictCursor


@contextmanager
def transaction():
    with pymysql.connect(
        host=os.getenv("SMAT_DB_HOST", "127.0.0.1"),
        port=int(os.getenv("SMAT_DB_PORT", "3306")),
        user=os.getenv("SMAT_DB_USER", "smat"),
        password=os.environ["SMAT_DB_PASSWORD"],
        database=os.getenv("SMAT_DB_NAME", "smat"),
        charset="utf8mb4",
        cursorclass=DictCursor,
        connect_timeout=5,
        read_timeout=10,
        write_timeout=10,
    ) as db:
        with db.cursor() as cur:
            yield cur
        db.commit()


def migrate():
    # MySQL DDL auto-commits. Each migration must be restartable statement by
    # statement and contain only simple semicolon-delimited statements.
    with transaction() as cur:
        cur.execute("SELECT GET_LOCK(CONCAT('smat:', DATABASE()), 10) AS locked")
        if cur.fetchone()["locked"] != 1:
            raise RuntimeError("Migration lock timed out")
        cur.execute(
            "CREATE TABLE IF NOT EXISTS migrations (name VARCHAR(128) PRIMARY KEY, digest BINARY(32) NOT NULL) ENGINE=InnoDB"
        )
        for file in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
            body = file.read_bytes()
            digest = hashlib.sha256(body).digest()
            cur.execute("SELECT digest FROM migrations WHERE name=%s", (file.name,))
            if row := cur.fetchone():
                if row["digest"] != digest:
                    raise RuntimeError(f"Changed migration: {file.name}")
                continue
            for sql in body.decode().split(";"):
                if sql.strip():
                    cur.execute(sql)
            cur.execute(
                "INSERT INTO migrations(name,digest) VALUES (%s,%s)",
                (file.name, digest),
            )


def event(cur, run, member, now, action, outcome, request=None):
    cur.execute(
        """INSERT INTO events(run_id,member_id,at_ms,action,outcome,request_id)
                   VALUES (%s,%s,%s,%s,%s,%s)""",
        (run, member, now, action, outcome, request),
    )
