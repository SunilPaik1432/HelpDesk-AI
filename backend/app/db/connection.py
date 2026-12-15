"""PostgreSQL + pgvector connection management using psycopg3."""

from contextlib import contextmanager
from typing import Iterator
import psycopg
from psycopg.rows import dict_row
from pgvector.psycopg import register_vector

from app.config import get_settings


class DatabaseUnavailableError(RuntimeError):
    """Raised when PostgreSQL cannot be reached or queried safely."""


def get_connection(register_vec: bool = True) -> psycopg.Connection:
    """Open a new psycopg3 connection configured with dict_row and pgvector."""
    settings = get_settings()
    try:
        conn = psycopg.connect(
            settings.database_url,
            row_factory=dict_row,
            connect_timeout=5,
        )
        if register_vec:
            try:
                register_vector(conn)
            except psycopg.Error:
                # Extension may not yet exist during pre-migration bootstrap
                pass
        return conn
    except psycopg.Error as exc:
        raise DatabaseUnavailableError(f"Database connection failed: {type(exc).__name__}") from exc


@contextmanager
def db_session(register_vec: bool = True, autocommit: bool = False) -> Iterator[psycopg.Connection]:
    """Context manager yielding a managed PostgreSQL connection."""
    conn = get_connection(register_vec=register_vec)
    conn.autocommit = autocommit
    try:
        yield conn
        if not autocommit:
            conn.commit()
    except Exception:
        if not autocommit:
            try:
                conn.rollback()
            except Exception:
                pass
        raise
    finally:
        conn.close()


def check_db_health() -> dict:
    """Check PostgreSQL connectivity and pgvector extension presence."""
    try:
        with db_session(register_vec=False) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT version() AS pg_version")
                pg_row = cur.fetchone()
                cur.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
                vec_row = cur.fetchone()
        return {
            "connected": True,
            "pg_version": pg_row["pg_version"] if pg_row else "unknown",
            "pgvector_installed": vec_row is not None,
            "pgvector_version": vec_row["extversion"] if vec_row else None,
        }
    except Exception as exc:
        return {
            "connected": False,
            "pg_version": None,
            "pgvector_installed": False,
            "pgvector_version": None,
            "error": str(exc),
        }
