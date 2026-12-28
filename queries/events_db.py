from datetime import datetime
from typing import Any, Dict, List, Optional

import pymysql

from queries.connection import _exists, _require_owned, db_cursor, execute_write, query_all


def _format_datetime_for_db(raw: Optional[str]) -> Optional[str]:
    """Normalize an HTML datetime-local string (YYYY-MM-DDTHH:MM) to MySQL DATETIME."""
    text = (raw or "").strip()
    if not text:
        return None
    normalized = text.replace("T", " ")
    if len(normalized) == 16:
        normalized += ":00"
    try:
        return datetime.strptime(normalized, "%Y-%m-%d %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise ValueError("Please provide a valid date and time (or leave blank for To be announced).") from exc


def _resolve_venue_id(cur, venue_id: Optional[int], new_venue_name: str) -> Optional[int]:
    clean = new_venue_name.strip()
    if clean:
        if len(clean) > 120:
            raise ValueError("Venue name must be 120 characters or fewer.")
        cur.execute("SELECT venue_id FROM `Venue_Area` WHERE LOWER(name) = %s LIMIT 1", (clean.lower(),))
        existing = cur.fetchone()
        if existing:
            return existing["venue_id"]
        cur.execute("INSERT INTO `Venue_Area` (name) VALUES (%s)", (clean,))
        return cur.lastrowid
    if venue_id is None:
        return None
    if not _exists(cur, "SELECT 1 FROM `Venue_Area` WHERE venue_id = %s LIMIT 1", (venue_id,)):
        raise ValueError("Selected venue was not found.")
    return venue_id


def _resolve_sponsor_id(cur, sponsor_id: Optional[int], new_sponsor_name: str, organizer_id: int) -> Optional[int]:
    clean = new_sponsor_name.strip()
    if clean:
        if len(clean) > 120:
            raise ValueError("Sponsor name must be 120 characters or fewer.")
        cur.execute("SELECT sponsor_id FROM `Sponsor` WHERE LOWER(name) = %s LIMIT 1", (clean.lower(),))
        existing = cur.fetchone()
        if existing:
            return existing["sponsor_id"]
        cur.execute("INSERT INTO `Sponsor` (name, organizer_id) VALUES (%s, %s)", (clean, organizer_id))
        return cur.lastrowid
    if sponsor_id is None:
        return None
    if not _exists(cur, "SELECT 1 FROM `Sponsor` WHERE sponsor_id = %s LIMIT 1", (sponsor_id,)):
        raise ValueError("Selected sponsor was not found.")
    return sponsor_id


def _format_event_row(row: Dict[str, Any]) -> Dict[str, Any]:
    start_val = row.get("start_at")
    row["start_at_str"] = str(start_val) if start_val else None
    row["start_at_input"] = str(start_val).replace(" ", "T")[:16] if start_val else ""
    return row


def list_venues() -> List[Dict[str, Any]]:
    """Return all Venue_Area rows ordered by name."""
    return query_all("SELECT venue_id, name FROM `Venue_Area` ORDER BY name ASC")


def list_sponsors() -> List[Dict[str, Any]]:
    """Return all Sponsor rows with their total contribution."""
    return query_all(
        "SELECT s.sponsor_id, s.name, s.organizer_id, COALESCE(SUM(c.amount), 0) AS total_contribution "
        "FROM `Sponsor` s LEFT JOIN `Contribution` c ON c.sponsor_id = s.sponsor_id "
        "GROUP BY s.sponsor_id, s.name, s.organizer_id ORDER BY s.name ASC"
    )


def list_sessions(
    search: str = "",
    participant_id: Optional[int] = None,
    organizer_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Return Session/Event rows with venue, sponsor, organizer, and attendance state."""
    query = search.strip().lower()
    params: List[Any] = []
    attending_expr = "0 AS is_attending"
    if participant_id is not None:
        attending_expr = (
            "EXISTS (SELECT 1 FROM `Attends` pa "
            "WHERE pa.session_id = s.session_id AND pa.participant_id = %s) AS is_attending"
        )
        params.append(participant_id)

    conditions: List[str] = []
    if organizer_id is not None:
        conditions.append("s.organizer_id = %s")
        params.append(organizer_id)
    if query:
        conditions.append(
            "(LOWER(s.title) LIKE %s OR LOWER(COALESCE(v.name, '')) LIKE %s "
            "OR LOWER(COALESCE(sp.name, '')) LIKE %s OR LOWER(u.full_name) LIKE %s "
            "OR CAST(s.session_id AS CHAR) LIKE %s)"
        )
        params.extend([f"%{query}%"] * 5)
    where = f"WHERE {' AND '.join(conditions)} " if conditions else ""
    sql = (
        "SELECT s.session_id, s.title, s.start_at, s.venue_id, v.name AS venue_name, "
        "s.sponsor_id, sp.name AS sponsor_name, "
        "COALESCE((SELECT SUM(c.amount) FROM `Contribution` c WHERE c.sponsor_id = s.sponsor_id), 0) AS sponsor_contribution, "
        "s.organizer_id, u.full_name AS organizer_name, o.department AS organizer_department, "
        "(SELECT COUNT(*) FROM `Attends` a WHERE a.session_id = s.session_id) AS attendee_count, "
        f"{attending_expr} "
        "FROM `Session` s "
        "JOIN `Organizer` o ON o.Organizer_id = s.organizer_id "
        "JOIN `User` u ON u.id = o.Organizer_id "
        "LEFT JOIN `Venue_Area` v ON v.venue_id = s.venue_id "
        "LEFT JOIN `Sponsor` sp ON sp.sponsor_id = s.sponsor_id "
        f"{where}ORDER BY s.start_at IS NULL ASC, s.start_at ASC, s.session_id DESC"
    )
    return [_format_event_row(dict(r)) for r in query_all(sql, tuple(params))]


def create_session(
    title: str,
    organizer_id: int,
    start_at: Optional[str] = None,
    venue_id: Optional[int] = None,
    new_venue_name: str = "",
    sponsor_id: Optional[int] = None,
    new_sponsor_name: str = "",
) -> Dict[str, Any]:
    """Create a new Session/Event. Date, venue, and sponsor are optional."""
    clean_title = title.strip()
    if not clean_title or len(clean_title) > 150:
        raise ValueError("Event title is required (max 150 characters).")
    formatted_start = _format_datetime_for_db(start_at)
    with db_cursor(commit=True) as cur:
        resolved_venue = _resolve_venue_id(cur, venue_id, new_venue_name)
        resolved_sponsor = _resolve_sponsor_id(cur, sponsor_id, new_sponsor_name, organizer_id)
        cur.execute(
            "INSERT INTO `Session` (title, start_at, venue_id, sponsor_id, organizer_id) "
            "VALUES (%s, %s, %s, %s, %s)",
            (clean_title, formatted_start, resolved_venue, resolved_sponsor, organizer_id),
        )
        session_id = cur.lastrowid
    return {
        "session_id": session_id,
        "title": clean_title,
        "start_at": formatted_start,
        "venue_id": resolved_venue,
        "sponsor_id": resolved_sponsor,
        "organizer_id": organizer_id,
    }


def update_session(
    session_id: int,
    organizer_id: int,
    title: str,
    start_at: Optional[str] = None,
    venue_id: Optional[int] = None,
    new_venue_name: str = "",
    sponsor_id: Optional[int] = None,
    new_sponsor_name: str = "",
) -> bool:
    """Update an existing Session/Event if created by organizer_id."""
    clean_title = title.strip()
    if not clean_title or len(clean_title) > 150:
        raise ValueError("Event title is required (max 150 characters).")
    formatted_start = _format_datetime_for_db(start_at)
    with db_cursor(commit=True) as cur:
        existing = _require_owned(
            cur,
            "SELECT organizer_id FROM `Session` WHERE session_id = %s LIMIT 1",
            session_id,
            organizer_id,
            "You can only edit events you created.",
        )
        if not existing:
            return False
        resolved_venue = _resolve_venue_id(cur, venue_id, new_venue_name)
        resolved_sponsor = _resolve_sponsor_id(cur, sponsor_id, new_sponsor_name, organizer_id)
        cur.execute(
            "UPDATE `Session` SET title = %s, start_at = %s, venue_id = %s, sponsor_id = %s "
            "WHERE session_id = %s AND organizer_id = %s",
            (clean_title, formatted_start, resolved_venue, resolved_sponsor, session_id, organizer_id),
        )
    return True


def delete_session(session_id: int, organizer_id: int) -> bool:
    """Delete an event if created by organizer_id."""
    with db_cursor(commit=True) as cur:
        existing = _require_owned(
            cur,
            "SELECT organizer_id FROM `Session` WHERE session_id = %s LIMIT 1",
            session_id,
            organizer_id,
            "You can only delete events you created.",
        )
        if not existing:
            return False
        cur.execute("DELETE FROM `Session` WHERE session_id = %s AND organizer_id = %s", (session_id, organizer_id))
        return cur.rowcount > 0


def attend_session(participant_id: int, session_id: int) -> bool:
    """Register a participant to attend a Session/Event."""
    try:
        with db_cursor(commit=True) as cur:
            if not _exists(cur, "SELECT 1 FROM `Session` WHERE session_id = %s LIMIT 1", (session_id,)):
                raise ValueError("Selected event was not found.")
            if _exists(
                cur,
                "SELECT 1 FROM `Attends` WHERE participant_id = %s AND session_id = %s LIMIT 1",
                (participant_id, session_id),
            ):
                raise ValueError("You are already attending this event.")
            cur.execute(
                "INSERT INTO `Attends` (participant_id, session_id) VALUES (%s, %s)",
                (participant_id, session_id),
            )
    except pymysql.err.IntegrityError as exc:
        raise ValueError("You are already attending this event.") from exc
    return True


def leave_session(participant_id: int, session_id: int) -> bool:
    """Remove a participant's attendance registration from a Session/Event."""
    return (
        execute_write(
            "DELETE FROM `Attends` WHERE participant_id = %s AND session_id = %s",
            (participant_id, session_id),
        )
        > 0
    )
