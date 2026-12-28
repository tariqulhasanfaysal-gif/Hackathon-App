from typing import Any, Dict, List, Optional

import pymysql

from queries.connection import _exists, _require_owned, db_cursor, generate_unique_item_id, query_all, query_one


def list_inventory_items(search: str = "", organizer_id: Optional[int] = None) -> List[Dict[str, Any]]:
    """Return Inventory_Item rows with organizer name and approved borrow count."""
    query = search.strip().lower()
    conditions, params = [], []
    if organizer_id is not None:
        conditions.append("i.organizer_id = %s")
        params.append(organizer_id)
    if query:
        conditions.append("(LOWER(i.name) LIKE %s OR CAST(i.item_id AS CHAR) LIKE %s)")
        like = f"%{query}%"
        params.extend([like, like])
    where = f"WHERE {' AND '.join(conditions)} " if conditions else ""
    sql = (
        "SELECT i.item_id, i.name, i.quantity_available, i.organizer_id, "
        "u.full_name AS organizer_name, "
        "COALESCE(SUM(CASE WHEN b.status = 'APPROVED' THEN b.quantity ELSE 0 END), 0) AS borrowed_count "
        "FROM `Inventory_Item` i "
        "JOIN `User` u ON u.id = i.organizer_id "
        "LEFT JOIN `Borrows` b ON b.item_id = i.item_id "
        f"{where}"
        "GROUP BY i.item_id, i.name, i.quantity_available, i.organizer_id, u.full_name "
        "ORDER BY i.name ASC, i.item_id ASC"
    )
    return query_all(sql, tuple(params))


def create_inventory_item(
    name: str,
    quantity_available: int,
    organizer_id: int,
    requested_item_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Create a shared hardware item with a unique 6-digit item_id."""
    clean_name = name.strip()
    if not clean_name or len(clean_name) > 120:
        raise ValueError("Item name is required (max 120 characters).")
    if quantity_available < 0:
        raise ValueError("Quantity available cannot be negative.")
    if requested_item_id is not None and not (100000 <= requested_item_id <= 999999):
        raise ValueError("Item ID must be a 6-digit number between 100000 and 999999.")

    try:
        with db_cursor(commit=True) as cur:
            if requested_item_id is not None:
                if _exists(cur, "SELECT 1 FROM `Inventory_Item` WHERE item_id = %s LIMIT 1", (requested_item_id,)):
                    raise ValueError(f"Item ID {requested_item_id} already exists.")
                item_id = requested_item_id
            else:
                item_id = generate_unique_item_id(cur)
            cur.execute(
                "INSERT INTO `Inventory_Item` (item_id, name, quantity_available, organizer_id) VALUES (%s, %s, %s, %s)",
                (item_id, clean_name, quantity_available, organizer_id),
            )
    except pymysql.err.IntegrityError as exc:
        raise ValueError("Item ID already exists or organizer account is invalid.") from exc
    return {"item_id": item_id, "name": clean_name, "quantity_available": quantity_available, "organizer_id": organizer_id}


def get_inventory_item(item_id: int) -> Optional[Dict[str, Any]]:
    """Fetch a single Inventory_Item row by item_id."""
    return query_one(
        "SELECT item_id, name, quantity_available, organizer_id FROM `Inventory_Item` WHERE item_id = %s LIMIT 1",
        (item_id,),
    )


def update_inventory_item(
    item_id: int,
    organizer_id: int,
    name: Optional[str] = None,
    quantity_available: Optional[int] = None,
) -> bool:
    """Update a hardware item's name and/or quantity_available if owned by organizer_id."""
    if quantity_available is not None and quantity_available < 0:
        raise ValueError("Quantity available cannot be negative.")
    clean_name = name.strip() if name is not None else None
    if clean_name is not None and (not clean_name or len(clean_name) > 120):
        raise ValueError("Item name is required (max 120 characters).")

    updates, params = [], []
    if clean_name is not None:
        updates.append("name = %s")
        params.append(clean_name)
    if quantity_available is not None:
        updates.append("quantity_available = %s")
        params.append(quantity_available)
    if not updates:
        return False

    with db_cursor(commit=True) as cur:
        row = _require_owned(
            cur,
            "SELECT organizer_id FROM `Inventory_Item` WHERE item_id = %s LIMIT 1",
            item_id,
            organizer_id,
            "You can only edit hardware items you added.",
        )
        if not row:
            return False
        cur.execute(
            f"UPDATE `Inventory_Item` SET {', '.join(updates)} WHERE item_id = %s AND organizer_id = %s",
            tuple(params + [item_id, organizer_id]),
        )
        return cur.rowcount > 0


def delete_inventory_item(item_id: int, organizer_id: int) -> bool:
    """Remove a hardware item by its unique item_id if owned by organizer_id."""
    with db_cursor(commit=True) as cur:
        row = _require_owned(
            cur,
            "SELECT organizer_id FROM `Inventory_Item` WHERE item_id = %s LIMIT 1",
            item_id,
            organizer_id,
            "You can only delete hardware items you added.",
        )
        if not row:
            return False
        cur.execute(
            "DELETE FROM `Inventory_Item` WHERE item_id = %s AND organizer_id = %s",
            (item_id, organizer_id),
        )
        return cur.rowcount > 0
