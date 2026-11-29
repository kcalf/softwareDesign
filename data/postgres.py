import json
from contextlib import contextmanager

import psycopg2
from psycopg2.extensions import parse_dsn

from data.repository import Files, empty_workspace, encode_workspace


class PostgresRepository:
    """Store the workspace aggregate and its files in a single transaction."""

    def __init__(self, dsn, initialize, require_tls=False):
        options = parse_dsn(dsn)
        if require_tls and options.get("sslmode", "") not in ("require", "verify-ca", "verify-full"):
            options["sslmode"] = "require"
        options.setdefault("connect_timeout", "10")
        self.options = options
        with self.cursor() as cursor:
            # Serialize initialization even if two deployments overlap.
            cursor.execute("SELECT pg_advisory_xact_lock(884701293)")
            cursor.execute("CREATE TABLE IF NOT EXISTS workspace (id INTEGER PRIMARY KEY, state TEXT NOT NULL)")
            cursor.execute("CREATE TABLE IF NOT EXISTS files (id TEXT PRIMARY KEY, content BYTEA NOT NULL)")
            cursor.execute("INSERT INTO workspace (id, state) VALUES (1, %s) ON CONFLICT (id) DO NOTHING",
                           (encode_workspace(empty_workspace()),))
            cursor.execute("SELECT state FROM workspace WHERE id=1 FOR UPDATE")
            before = cursor.fetchone()[0]
            state = json.loads(before)
            initialize(state)
            self.store_if_changed(cursor, state, before)

    @contextmanager
    def cursor(self):
        conn = psycopg2.connect(**self.options)
        try:
            with conn, conn.cursor() as cursor:
                yield cursor
        finally:
            conn.close()

    @contextmanager
    def transaction(self):
        with self.cursor() as cursor:
            cursor.execute("SELECT state FROM workspace WHERE id=1 FOR UPDATE")
            before = cursor.fetchone()[0]
            state = json.loads(before)
            yield state, Files(cursor, "%s")
            self.store_if_changed(cursor, state, before)

    @staticmethod
    def store_if_changed(cursor, state, before):
        encoded = encode_workspace(state)
        if encoded != before:
            cursor.execute("UPDATE workspace SET state=%s WHERE id=1", (encoded,))
