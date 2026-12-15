"""PostgreSQL + pgvector connection pool management using psycopg3."""

from contextlib import contextmanager
from queue import Empty, Full, LifoQueue
from threading import Lock
from typing import Iterator
import psycopg
from psycopg.rows import dict_row
from pgvector.psycopg import register_vector

from app.config import get_settings


class DatabaseUnavailableError(RuntimeError):
    """Raised when PostgreSQL cannot be reached or queried safely."""


_POOL_MAX = 8
_pool_lock = Lock()
_pool: LifoQueue[tuple[psycopg.Connection, bool]] = LifoQueue(maxsize=_POOL_MAX)
_pool_dsn: str = ""


def _open_new_connection(register_vec: bool) -> psycopg.Connection:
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
                pass
        return conn
    except psycopg.Error as exc:
        raise DatabaseUnavailableError(f"Database connection failed: {type(exc).__name__}") from exc


def get_connection(register_vec: bool = True) -> psycopg.Connection:
    """Borrow a warm psycopg3 connection or open a new one."""
    global _pool_dsn
    dsn = get_settings().database_url
    with _pool_lock:
        if _pool_dsn != dsn:
            while not _pool.empty():
                try:
                    old_conn, _ = _pool.get_nowait()
                    old_conn.close()
                except Exception:
                    pass
            _pool_dsn = dsn

    while True:
        try:
            conn, has_vec = _pool.get_nowait()
        except Empty:
            break
        if conn.closed:
            continue
        try:
            if register_vec and not has_vec:
                register_vector(conn)
                has_vec = True
            return conn
        except Exception:
            try:
                conn.close()
            except Exception:
                pass

    return _open_new_connection(register_vec=register_vec)


def _return_connection(conn: psycopg.Connection, register_vec: bool) -> None:
    if conn.closed:
        return
    try:
        if conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
            conn.rollback()
        conn.autocommit = False
        _pool.put_nowait((conn, register_vec))
    except (Full, Exception):
        try:
            conn.close()
        except Exception:
            pass


def close_db_pool() -> None:
    """Close all pooled connections cleanly."""
    while not _pool.empty():
        try:
            conn, _ = _pool.get_nowait()
            conn.close()
        except Exception:
            pass


@contextmanager
def db_session(register_vec: bool = True, autocommit: bool = False) -> Iterator[psycopg.Connection]:
    """Context manager yielding a pooled PostgreSQL connection."""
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
        try:
            conn.close()
        except Exception:
            pass
        raise
    else:
        _return_connection(conn, register_vec=register_vec)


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
