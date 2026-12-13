"""User registration, authentication, and profile retrieval."""

from __future__ import annotations

import re
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

from app.database import get_connection, utc_now_iso
from app.modules.domains_module import validate_domain

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def register_user(
    db_path: str,
    full_name: str,
    email: str,
    password: str,
    preferred_domain: str = "software_engineering",
) -> dict[str, Any]:
    """Create a new user account with salted password hashing."""
    clean_name = (full_name or "").strip()
    clean_email = (email or "").strip().lower()
    if len(clean_name) < 2:
        raise ValueError("Full name must be at least 2 characters.")
    if not EMAIL_RE.match(clean_email):
        raise ValueError("Please enter a valid email address.")
    if not password or len(password) < 6:
        raise ValueError("Password must be at least 6 characters.")
    validate_domain(preferred_domain)

    pw_hash = generate_password_hash(password)
    created_at = utc_now_iso()

    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (clean_email,)).fetchone()
        if existing:
            raise ValueError("An account with this email already exists.")
        cur = conn.execute(
            """
            INSERT INTO users (full_name, email, password_hash, preferred_domain, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (clean_name, clean_email, pw_hash, preferred_domain, created_at),
        )
        user_id = int(cur.lastrowid)

    return {
        "id": user_id,
        "full_name": clean_name,
        "email": clean_email,
        "preferred_domain": preferred_domain,
        "created_at": created_at,
    }


def authenticate_user(db_path: str, email: str, password: str) -> dict[str, Any]:
    """Verify email and password, returning user profile or raising PermissionError."""
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        raise ValueError("Email and password are required.")

    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, full_name, email, password_hash, preferred_domain, created_at FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()

    if not row or not check_password_hash(row["password_hash"], password):
        raise PermissionError("Invalid email or password.")

    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "preferred_domain": row["preferred_domain"],
        "created_at": row["created_at"],
    }


def get_user_by_id(db_path: str, user_id: int) -> dict[str, Any] | None:
    """Fetch public user profile by primary key."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, full_name, email, preferred_domain, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "preferred_domain": row["preferred_domain"],
        "created_at": row["created_at"],
    }
