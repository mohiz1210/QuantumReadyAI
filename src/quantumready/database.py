"""Privileged schema setup only. Application traffic uses Supabase Auth and RLS."""

from pathlib import Path

import psycopg
from hashlib import sha256
import json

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


def seed_knowledge() -> tuple[int, int]:
    """Upsert reviewed source summaries and passages from the checked-in seed file."""
    from .knowledge import load_corpus

    corpus = load_corpus()
    source_count = passage_count = 0
    with connect() as connection, connection.cursor() as cursor:
        for source in corpus["sources"]:
            source_id = source["id"]
            digest = sha256(json.dumps(source, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            cursor.execute("""insert into public.qr_knowledge_sources
                (id,title,url,publisher,published,reviewed_at,status,corpus_version,content_sha256)
                values (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                on conflict (id) do update set title=excluded.title,url=excluded.url,
                publisher=excluded.publisher,published=excluded.published,
                reviewed_at=excluded.reviewed_at,status=excluded.status,
                corpus_version=excluded.corpus_version,content_sha256=excluded.content_sha256,
                updated_at=now()""",
                (source_id, source["title"], source["url"], source["publisher"],
                 source["published"], source["reviewed_at"], source["status"], corpus["version"], digest))
            source_count += 1
            for passage in source["passages"]:
                passage_id = f"{source_id}-{passage['id']}"
                passage_digest = sha256(passage["text"].encode()).hexdigest()
                cursor.execute("""insert into public.qr_knowledge_passages
                    (id,source_id,section,tags,content,content_sha256)
                    values (%s,%s,%s,%s,%s,%s)
                    on conflict (id) do update set source_id=excluded.source_id,
                    section=excluded.section,tags=excluded.tags,content=excluded.content,
                    content_sha256=excluded.content_sha256,updated_at=now()""",
                    (passage_id, source_id, passage["section"], passage["tags"],
                     passage["text"], passage_digest))
                passage_count += 1
    return source_count, passage_count
