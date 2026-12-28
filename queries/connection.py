from contextlib import contextmanager
import secrets
from typing import Any, Dict, List, Optional

from werkzeug.security import generate_password_hash

from db import get_db


def hash_password(password: str) -> str:
    # Use pbkdf2:sha256 for compatibility with macOS LibreSSL Python builds.
    return generate_password_hash(password, method="pbkdf2:sha256")


def get_connection():
    return get_db()


@contextmanager
def db_cursor(commit: bool = False):
    """Yield a DictCursor; commit on success when commit=True, rollback on error."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            yield cur
        if commit:
            conn.commit()
    except Exception:
        if commit:
            conn.rollback()
        raise
    finally:
        conn.close()


def query_all(sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
    with db_cursor() as cur:
        cur.execute(sql, params)
        return list(cur.fetchall())


def query_one(sql: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
    with db_cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone()


def execute_write(sql: str, params: tuple = ()) -> int:
    with db_cursor(commit=True) as cur:
        cur.execute(sql, params)
        return cur.rowcount


def _count(cur, sql: str, params: tuple = ()) -> int:
    cur.execute(sql, params)
    return cur.fetchone()["cnt"]


def _exists(cur, sql: str, params: tuple = ()) -> bool:
    cur.execute(sql, params)
    return cur.fetchone() is not None


def _require_owned(cur, sql: str, item_id: int, owner_id: int, msg: str) -> Optional[Dict[str, Any]]:
    cur.execute(sql, (item_id,))
    row = cur.fetchone()
    if row and row["organizer_id"] != owner_id:
        raise PermissionError(msg)
    return row


def generate_random_6_digit_id() -> int:
    return secrets.randbelow(900000) + 100000


def _generate_unique_id(cur, sql: str, label: str, max_attempts: int = 50) -> int:
    for _ in range(max_attempts):
        candidate = generate_random_6_digit_id()
        if not _exists(cur, sql, (candidate,)):
            return candidate
    raise RuntimeError(f"Could not generate a unique 6-digit {label}. Please try again.")


def generate_unique_user_id(cur, max_attempts: int = 50) -> int:
    """Generate a random 6-digit User.id (100000-999999) not already in use."""
    return _generate_unique_id(cur, "SELECT 1 FROM `User` WHERE id = %s LIMIT 1", "User ID", max_attempts)


def generate_unique_item_id(cur, max_attempts: int = 50) -> int:
    """Generate a random 6-digit Inventory_Item.item_id (100000-999999) not already in use."""
    return _generate_unique_id(
        cur, "SELECT 1 FROM `Inventory_Item` WHERE item_id = %s LIMIT 1", "Item ID", max_attempts
    )
