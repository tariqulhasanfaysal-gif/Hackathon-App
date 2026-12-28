from typing import Any, Dict, List, Optional

import pymysql

from queries.connection import _exists, db_cursor, generate_unique_user_id, hash_password, query_all

ROLE_TABLES = {
    "participant": "Participant",
    "organizer": "Organizer",
    "volunteer": "Volunteer",
    "judge": "Judge",
    "admin": "Admin",
}
ROLE_PK_COLUMNS = {
    "participant": "user_id",
    "organizer": "Organizer_id",
    "volunteer": "volunteer_id",
    "judge": "judge_id",
    "admin": "Admin_id",
}
ROLE_ID_COLUMNS = {"volunteer": "volunteer_code"}
ROLE_EXTRA_COLUMNS = {
    "participant": "r.phone_number, r.institution, r.team_id",
    "organizer": "r.department",
    "volunteer": "r.volunteer_code",
    "judge": "r.organization, r.expertise",
    "admin": "r.admin_name",
}


def list_participants() -> List[Dict[str, Any]]:
    """Return all participants for hardware check-out selection."""
    return query_all(
        "SELECT u.id, u.full_name, u.email, p.phone_number, p.institution "
        "FROM `Participant` p JOIN `User` u ON u.id = p.user_id "
        "ORDER BY u.full_name ASC, u.id ASC"
    )


def find_user_by_role_and_identifier(role: str, identifier: str) -> Optional[Dict[str, Any]]:
    """Find a user belonging to `role` matching User.id, role-specific ID, or User.email."""
    if role not in ROLE_TABLES:
        return None
    raw = identifier.strip()  ##mail naki digit sheta dekhbe
    if not raw:
        return None
    lower = raw.lower()
    role_id_col = ROLE_ID_COLUMNS.get(role)

    conditions = ["LOWER(u.email) = %s"]
    params: List[Any] = [lower]
    if raw.isdigit():  ##digits hoile id te add hobe
        conditions.append("u.id = %s")
        params.append(int(raw))
    if role_id_col:
        conditions.append(f"LOWER(r.{role_id_col}) = %s")
        params.append(lower)

    sql = (  ##sql query create hoitese
        f"SELECT u.id, u.email, u.full_name, u.password_hash, u.role, {ROLE_EXTRA_COLUMNS[role]} "
        f"FROM `User` u INNER JOIN `{ROLE_TABLES[role]}` r ON r.{ROLE_PK_COLUMNS[role]} = u.id "
        f"WHERE ({' OR '.join(conditions)}) LIMIT 1"
    )
    with db_cursor() as cur:  ##connection create kortesi database er shathe
        cur.execute(sql, tuple(params))  # tuple e parameter pass kore ditesi
        return cur.fetchone()  # fetch dile onekgula row ashe, fetchone dile ekta row ashe
    # return hobe auth.controller e


##create kortese account
def create_user_with_role(
    role: str,
    email: str,
    full_name: str,
    password: str,
    phone_number: str = "",
    institution: str = "",
    volunteer_id: str = "",
    requested_user_id: Optional[int] = None,
) -> Dict[str, Any]:
    if role not in ("participant", "volunteer"):
        raise ValueError("Self-signup is only enabled for participant and volunteer.")
    if requested_user_id is not None and not (100000 <= requested_user_id <= 999999):
        raise ValueError("User ID must be a 6-digit number between 100000 and 999999.")

    normalized_email = email.strip().lower()
    pw_hash = hash_password(password)
    try:
        with db_cursor(commit=True) as cur:
            id_exists = requested_user_id is not None and _exists(
                cur, "SELECT 1 FROM `User` WHERE id = %s LIMIT 1", (requested_user_id,)
            )
            email_exists = _exists(cur, "SELECT 1 FROM `User` WHERE LOWER(email) = %s LIMIT 1", (normalized_email,))
            if id_exists and email_exists:
                raise ValueError(f"User ID {requested_user_id} and email {normalized_email} already exist.")
            if id_exists:
                raise ValueError(f"User ID {requested_user_id} already exists.")
            if email_exists:
                raise ValueError(f"An account with email {normalized_email} already exists.")

            if role == "participant" and _exists(
                cur, "SELECT 1 FROM `Participant` WHERE phone_number = %s LIMIT 1", (phone_number.strip(),)
            ):
                raise ValueError("A participant with this phone number already exists.")
            if role == "volunteer" and volunteer_id.strip() and _exists(
                cur, "SELECT 1 FROM `Volunteer` WHERE LOWER(volunteer_code) = %s LIMIT 1", (volunteer_id.strip().lower(),)
            ):
                raise ValueError("That volunteer code is already taken.")

            user_id = requested_user_id if requested_user_id is not None else generate_unique_user_id(cur)
            cur.execute(
                "INSERT INTO `User` (id, email, full_name, password_hash, role) VALUES (%s, %s, %s, %s, %s)",
                (user_id, normalized_email, full_name.strip(), pw_hash, role),
            )
            if role == "participant":  # participant hoile participant table e upload
                cur.execute(
                    "INSERT INTO `Participant` (user_id, phone_number, institution) VALUES (%s, %s, %s)",
                    (user_id, phone_number.strip(), institution.strip()),
                )
            else:  # volunteer hoile volunteeer table e upload
                cur.execute(
                    "INSERT INTO `Volunteer` (volunteer_id, volunteer_code) VALUES (%s, %s)",
                    (user_id, volunteer_id.strip() or None),
                )
    except pymysql.err.IntegrityError as exc:
        raise ValueError("User ID, email, phone number, or volunteer code already exists.") from exc
    return {"id": user_id, "email": normalized_email, "full_name": full_name.strip()}
