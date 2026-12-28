from typing import Any, Dict, List, Optional

from queries.connection import _require_owned, db_cursor, execute_write, query_all


def list_borrows(
    organizer_id: Optional[int] = None,
    participant_id: Optional[int] = None,
    status: Optional[str] = None,
    search: str = "",
) -> List[Dict[str, Any]]:
    """Return borrow/request records joining Borrows, Inventory_Item, Session, Participant, and User."""
    query = search.strip().lower()
    conditions, params = [], []
    if organizer_id is not None:
        conditions.append("i.organizer_id = %s")
        params.append(organizer_id)
    if participant_id is not None:
        conditions.append("b.participant_id = %s")
        params.append(participant_id)
    if status is not None:
        conditions.append("b.status = %s")
        params.append(status)
    if query:
        conditions.append(
            "(LOWER(i.name) LIKE %s OR CAST(i.item_id AS CHAR) LIKE %s "
            "OR LOWER(u.full_name) LIKE %s OR LOWER(u.email) LIKE %s "
            "OR CAST(b.participant_id AS CHAR) LIKE %s OR LOWER(COALESCE(s.title, '')) LIKE %s)"
        )
        params.extend([f"%{query}%"] * 6)
    where = f"WHERE {' AND '.join(conditions)} " if conditions else ""
    sql = (
        "SELECT b.participant_id, u.full_name AS participant_name, u.email AS participant_email, "
        "p.phone_number, p.institution, b.item_id, i.name AS item_name, i.quantity_available, "
        "b.quantity, b.status, b.session_id, s.title AS event_title, b.requested_at, "
        "i.organizer_id, ou.full_name AS organizer_name "
        "FROM `Borrows` b "
        "JOIN `Inventory_Item` i ON i.item_id = b.item_id "
        "JOIN `Participant` p ON p.user_id = b.participant_id "
        "JOIN `User` u ON u.id = p.user_id "
        "JOIN `User` ou ON ou.id = i.organizer_id "
        "LEFT JOIN `Session` s ON s.session_id = b.session_id "
        f"{where}ORDER BY (b.status = 'PENDING') DESC, b.requested_at DESC, i.name ASC"
    )
    return query_all(sql, tuple(params))


def request_borrow_item(participant_id: int, session_id: int, item_id: int, quantity: int) -> Dict[str, Any]:
    """Create a PENDING borrow request for an event the participant attends."""
    if quantity <= 0:
        raise ValueError("Requested quantity must be at least 1.")

    with db_cursor(commit=True) as cur:
        cur.execute(
            "SELECT s.session_id, s.title, s.organizer_id "
            "FROM `Attends` a JOIN `Session` s ON s.session_id = a.session_id "
            "WHERE a.participant_id = %s AND a.session_id = %s LIMIT 1",
            (participant_id, session_id),
        )
        ev = cur.fetchone()
        if not ev:
            raise PermissionError("You must be attending this event to request its organizer's items.")

        cur.execute(
            "SELECT item_id, name, quantity_available, organizer_id FROM `Inventory_Item` WHERE item_id = %s LIMIT 1",
            (item_id,),
        )
        item = cur.fetchone()
        if not item:
            raise ValueError(f"Hardware item #{item_id} was not found.")
        if item["organizer_id"] != ev["organizer_id"]:
            raise PermissionError("That item is not managed by this event's organizer.")
        if item["quantity_available"] <= 0:
            raise ValueError(f"'{item['name']}' (#{item_id}) is currently out of stock.")
        if quantity > item["quantity_available"]:
            raise ValueError(f"Only {item['quantity_available']} unit(s) of '{item['name']}' are currently available.")

        cur.execute(
            "SELECT status FROM `Borrows` WHERE participant_id = %s AND item_id = %s LIMIT 1",
            (participant_id, item_id),
        )
        existing = cur.fetchone()
        if existing:
            if existing["status"] == "PENDING":
                raise ValueError(f"You already have a pending request for '{item['name']}' (#{item_id}).")
            if existing["status"] == "APPROVED":
                raise ValueError(f"You are already borrowing '{item['name']}' (#{item_id}).")
            cur.execute(
                "UPDATE `Borrows` SET session_id = %s, quantity = %s, status = 'PENDING', "
                "requested_at = CURRENT_TIMESTAMP WHERE participant_id = %s AND item_id = %s",
                (session_id, quantity, participant_id, item_id),
            )
        else:
            cur.execute(
                "INSERT INTO `Borrows` (participant_id, item_id, session_id, quantity, status) "
                "VALUES (%s, %s, %s, %s, 'PENDING')",
                (participant_id, item_id, session_id, quantity),
            )
    return {"item_id": item_id, "item_name": item["name"], "quantity": quantity, "event_title": ev["title"]}


def cancel_borrow_request(participant_id: int, item_id: int) -> bool:
    """Allow a participant to cancel their own PENDING borrow request."""
    return (
        execute_write(
            "DELETE FROM `Borrows` WHERE participant_id = %s AND item_id = %s AND status = 'PENDING'",
            (participant_id, item_id),
        )
        > 0
    )


def approve_borrow_request(participant_id: int, item_id: int, organizer_id: int) -> Dict[str, Any]:
    """Approve a PENDING borrow request and decrement stock atomically."""
    with db_cursor(commit=True) as cur:
        item = _require_owned(
            cur,
            "SELECT item_id, name, quantity_available, organizer_id FROM `Inventory_Item` WHERE item_id = %s FOR UPDATE",
            item_id,
            organizer_id,
            "You can only approve requests for hardware items you added.",
        )
        if not item:
            raise ValueError(f"Hardware item #{item_id} was not found.")

        cur.execute(
            "SELECT b.quantity, b.status, u.full_name AS participant_name "
            "FROM `Borrows` b JOIN `User` u ON u.id = b.participant_id "
            "WHERE b.participant_id = %s AND b.item_id = %s FOR UPDATE",
            (participant_id, item_id),
        )
        req = cur.fetchone()
        if not req or req["status"] != "PENDING":
            raise ValueError("Pending borrow request was not found.")
        if item["quantity_available"] < req["quantity"]:
            raise ValueError(
                f"Not enough stock for '{item['name']}' (#{item_id}): "
                f"requested {req['quantity']}, available {item['quantity_available']}."
            )

        cur.execute(
            "UPDATE `Borrows` SET status = 'APPROVED' "
            "WHERE participant_id = %s AND item_id = %s AND status = 'PENDING'",
            (participant_id, item_id),
        )
        cur.execute(
            "UPDATE `Inventory_Item` SET quantity_available = quantity_available - %s "
            "WHERE item_id = %s AND organizer_id = %s AND quantity_available >= %s",
            (req["quantity"], item_id, organizer_id, req["quantity"]),
        )
        if cur.rowcount != 1:
            raise ValueError("Not enough stock available to approve this request.")
    return {
        "participant_id": participant_id,
        "participant_name": req["participant_name"],
        "item_id": item_id,
        "item_name": item["name"],
        "quantity": req["quantity"],
        "quantity_available": item["quantity_available"] - req["quantity"],
    }


def reject_borrow_request(participant_id: int, item_id: int, organizer_id: int) -> Optional[Dict[str, Any]]:
    """Reject a PENDING borrow request for an organizer's item."""
    with db_cursor(commit=True) as cur:
        item = _require_owned(
            cur,
            "SELECT item_id, name, organizer_id FROM `Inventory_Item` WHERE item_id = %s LIMIT 1",
            item_id,
            organizer_id,
            "You can only reject requests for hardware items you added.",
        )
        if not item:
            return None
        cur.execute(
            "SELECT b.quantity, u.full_name AS participant_name "
            "FROM `Borrows` b JOIN `User` u ON u.id = b.participant_id "
            "WHERE b.participant_id = %s AND b.item_id = %s AND b.status = 'PENDING' LIMIT 1",
            (participant_id, item_id),
        )
        req = cur.fetchone()
        if not req:
            return None
        cur.execute(
            "UPDATE `Borrows` SET status = 'REJECTED' "
            "WHERE participant_id = %s AND item_id = %s AND status = 'PENDING'",
            (participant_id, item_id),
        )
    return {
        "participant_id": participant_id,
        "participant_name": req["participant_name"],
        "item_id": item_id,
        "item_name": item["name"],
        "quantity": req["quantity"],
    }


def checkin_inventory_item(participant_id: int, item_id: int, organizer_id: int) -> Optional[Dict[str, Any]]:
    """Check in an APPROVED borrowed item and restore stock atomically."""
    with db_cursor(commit=True) as cur:
        item = _require_owned(
            cur,
            "SELECT item_id, name, quantity_available, organizer_id FROM `Inventory_Item` WHERE item_id = %s FOR UPDATE",
            item_id,
            organizer_id,
            "You can only check in hardware items you added.",
        )
        if not item:
            return None
        cur.execute(
            "SELECT b.quantity, u.full_name "
            "FROM `Borrows` b JOIN `User` u ON u.id = b.participant_id "
            "WHERE b.participant_id = %s AND b.item_id = %s AND b.status = 'APPROVED' FOR UPDATE",
            (participant_id, item_id),
        )
        req = cur.fetchone()
        if not req:
            return None
        cur.execute(
            "UPDATE `Borrows` SET status = 'RETURNED' "
            "WHERE participant_id = %s AND item_id = %s AND status = 'APPROVED'",
            (participant_id, item_id),
        )
        cur.execute(
            "UPDATE `Inventory_Item` SET quantity_available = quantity_available + %s "
            "WHERE item_id = %s AND organizer_id = %s",
            (req["quantity"], item_id, organizer_id),
        )
    return {
        "participant_id": participant_id,
        "participant_name": req["full_name"],
        "item_id": item_id,
        "item_name": item["name"],
        "quantity": req["quantity"],
        "quantity_available": item["quantity_available"] + req["quantity"],
    }
