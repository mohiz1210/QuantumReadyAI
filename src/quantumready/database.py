"""Privileged schema setup only. Application traffic uses Supabase Auth and RLS."""

from pathlib import Path

import psycopg

from .config import required


def connect():
    return psycopg.connect(required("DATABASE_URL"), connect_timeout=15, sslmode="require")


def check_database() -> None:
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("select 1")
            if cursor.fetchone() != (1,):
                raise RuntimeError("Database health check failed.")


def migrate(directory: Path) -> list[str]:
    migrations = sorted(directory.glob("[0-9]*.sql"))
    if not migrations:
        raise ValueError("No SQL migrations found in the selected directory.")
    applied = []
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("select pg_advisory_xact_lock(716253901)")
            cursor.execute("create schema if not exists qr_internal")
            cursor.execute("revoke all on schema qr_internal from public, anon, authenticated")
            cursor.execute("""create table if not exists qr_internal.migrations (
                name text primary key, applied_at timestamptz not null default now()
            )""")
            for migration in migrations:
                cursor.execute("select 1 from qr_internal.migrations where name = %s", (migration.name,))
                if cursor.fetchone():
                    continue
                cursor.execute(migration.read_text(encoding="utf-8"))
                cursor.execute("insert into qr_internal.migrations(name) values (%s)", (migration.name,))
                applied.append(migration.name)
    return applied
