"""One-step database bootstrap: create DB if missing, enable pgvector, migrate, seed, index."""

import os
from urllib.parse import urlparse, urlunparse
import psycopg

from app.config import get_settings
from app.db.migrate import run_migrations
from app.db.seed import seed_database
from app.rag.indexer import index_all_policies


def ensure_database_and_pgvector() -> dict:
    """Create target database if missing and ensure pgvector extension is enabled."""
    settings = get_settings()
    parsed = urlparse(settings.database_url)
    target_db = parsed.path.lstrip("/") or "helpdesk_ai"
    admin_url = urlunparse(parsed._replace(path="/postgres"))

    created_db = False
    with psycopg.connect(admin_url, autocommit=True, connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (target_db,))
            if not cur.fetchone():
                cur.execute(f'CREATE DATABASE "{target_db}"')
                created_db = True

    with psycopg.connect(settings.database_url, autocommit=True, connect_timeout=5) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cur.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            row = cur.fetchone()
            pgvec_ver = row[0] if row else None

    return {"database": target_db, "created": created_db, "pgvector_version": pgvec_ver}


def bootstrap_all() -> dict:
    """Run full database bootstrap, migrations, seed data, and RAG policy indexing."""
    db_info = ensure_database_and_pgvector()
    migrations = run_migrations()
    seeded = seed_database()
    indexed = index_all_policies()
    return {
        "database": db_info,
        "migrations_applied": migrations,
        "seeded": seeded,
        "indexed_documents": len(indexed),
    }


if __name__ == "__main__":
    print(bootstrap_all())
