"""Idempotent SQL migration runner for HelpDesk AI."""

from pathlib import Path
from app.db.connection import db_session

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def run_migrations() -> list[str]:
    """Apply all pending SQL migrations in lexical order."""
    applied_now: list[str] = []
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    filename VARCHAR(255) PRIMARY KEY,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute("SELECT filename FROM schema_migrations")
            already_applied = {row["filename"] for row in cur.fetchall()}

            for sql_file in sorted(MIGRATIONS_DIR.glob("*.sql")):
                if sql_file.name in already_applied:
                    continue
                sql_text = sql_file.read_text(encoding="utf-8")
                cur.execute(sql_text)
                cur.execute(
                    "INSERT INTO schema_migrations (filename) VALUES (%s)",
                    (sql_file.name,),
                )
                applied_now.append(sql_file.name)
    return applied_now


if __name__ == "__main__":
    migrated = run_migrations()
    print(f"Applied migrations: {migrated or 'none (up to date)'}")
