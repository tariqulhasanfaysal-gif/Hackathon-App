from typing import Any, Dict

from queries.connection import _count, db_cursor


def get_role_view(role: str, user_id: int) -> Dict[str, Any]:
    """Return summary counts and table sections for the single role-aware /home view."""
    with db_cursor() as cur:
        if role == "participant":
            cur.execute(
                "SELECT p.institution, t.name AS team_name, pr.title AS project_title "
                "FROM `Participant` p LEFT JOIN `Team` t ON t.team_id = p.team_id "
                "LEFT JOIN `Project` pr ON pr.team_id = p.team_id WHERE p.user_id = %s",
                (user_id,),
            )
            info = cur.fetchone() or {}
            submissions = _count(
                cur,
                "SELECT COUNT(*) AS cnt FROM `Submission` s "
                "JOIN `Project` pr ON pr.project_id = s.project_id "
                "JOIN `Participant` p ON p.team_id = pr.team_id WHERE p.user_id = %s",
                (user_id,),
            )
            sessions_cnt = _count(cur, "SELECT COUNT(*) AS cnt FROM `Attends` WHERE participant_id = %s", (user_id,))
            certs = _count(cur, "SELECT COUNT(*) AS cnt FROM `Certificate` WHERE participant_id = %s", (user_id,))
            cur.execute(
                "SELECT title, start_at FROM `Session` "
                "ORDER BY start_at IS NULL ASC, start_at ASC, session_id DESC LIMIT 5"
            )
            upcoming = [[r["title"], str(r["start_at"]) if r["start_at"] else "To be announced"] for r in cur.fetchall()]
            return {
                "summary": {
                    "Team": info.get("team_name") or "Not assigned",
                    "Submissions": submissions,
                    "Sessions Attended": sessions_cnt,
                    "Certificates": certs,
                },
                "sections": [
                    {
                        "title": "Team & Project",
                        "icon": "fa-diagram-project",
                        "columns": ["Field", "Value"],
                        "rows": [
                            ["Team", info.get("team_name") or "Not assigned"],
                            ["Institution", info.get("institution") or "—"],
                            ["Project", info.get("project_title") or "No project yet"],
                        ],
                    },
                    {"title": "Upcoming Sessions", "icon": "fa-calendar-days", "columns": ["Session", "Starts At"], "rows": upcoming},
                ],
            }

        if role == "organizer":
            summary = {
                "Bookings": _count(cur, "SELECT COUNT(*) AS cnt FROM `Booking` WHERE organizer_id = %s", (user_id,)),
                "Sessions": _count(cur, "SELECT COUNT(*) AS cnt FROM `Session` WHERE organizer_id = %s", (user_id,)),
                "Inventory Items": _count(cur, "SELECT COUNT(*) AS cnt FROM `Inventory_Item`"),
                "Sponsors": _count(cur, "SELECT COUNT(*) AS cnt FROM `Sponsor` WHERE organizer_id = %s", (user_id,)),
            }
            cur.execute(
                "SELECT v.name AS venue_name, t.name AS team_name, b.start_at "
                "FROM `Booking` b JOIN `Venue_Area` v ON v.venue_id = b.venue_id "
                "JOIN `Team` t ON t.team_id = b.team_id "
                "WHERE b.organizer_id = %s ORDER BY b.start_at ASC LIMIT 5",
                (user_id,),
            )
            bookings = [[r["venue_name"], r["team_name"], str(r["start_at"])] for r in cur.fetchall()]
            cur.execute("SELECT item_id, name, quantity_available FROM `Inventory_Item` ORDER BY name ASC, item_id ASC LIMIT 5")
            items = [[r["item_id"], r["name"], r["quantity_available"]] for r in cur.fetchall()]
            return {
                "summary": summary,
                "sections": [
                    {"title": "Venue Bookings", "icon": "fa-building", "columns": ["Venue Area", "Team", "Start At"], "rows": bookings},
                    {"title": "Shared Hardware Inventory", "icon": "fa-boxes-stacked", "columns": ["Item ID", "Item", "Available Qty"], "rows": items},
                ],
            }

        if role == "volunteer":
            shifts_cnt = _count(cur, "SELECT COUNT(*) AS cnt FROM `Works` WHERE volunteer_id = %s", (user_id,))
            incidents_cnt = _count(cur, "SELECT COUNT(*) AS cnt FROM `Incident` WHERE reported_by = %s", (user_id,))
            cur.execute(
                "SELECT vs.shift_id, vs.capacity FROM `Works` w "
                "JOIN `Volunteer_Shift` vs ON vs.shift_id = w.shift_id "
                "WHERE w.volunteer_id = %s ORDER BY vs.shift_id ASC",
                (user_id,),
            )
            shifts = [[r["shift_id"], r["capacity"]] for r in cur.fetchall()]
            cur.execute(
                "SELECT incident_id, severity FROM `Incident` WHERE reported_by = %s ORDER BY incident_id DESC LIMIT 5",
                (user_id,),
            )
            incidents = [[r["incident_id"], r["severity"]] for r in cur.fetchall()]
            return {
                "summary": {"Assigned Shifts": shifts_cnt, "Incidents Reported": incidents_cnt},
                "sections": [
                    {"title": "Assigned Shifts (Works)", "icon": "fa-clock", "columns": ["Shift ID", "Capacity"], "rows": shifts},
                    {"title": "Incidents Reported", "icon": "fa-triangle-exclamation", "columns": ["Incident ID", "Severity"], "rows": incidents},
                ],
            }

        if role == "judge":
            scores_cnt = _count(cur, "SELECT COUNT(*) AS cnt FROM `Score` WHERE judge_id = %s", (user_id,))
            awards_cnt = _count(cur, "SELECT COUNT(*) AS cnt FROM `Award_Judge` WHERE judge_id = %s", (user_id,))
            cur.execute(
                "SELECT pr.title, sc.submission_id, sc.score FROM `Score` sc "
                "JOIN `Submission` s ON s.submission_id = sc.submission_id "
                "JOIN `Project` pr ON pr.project_id = s.project_id "
                "WHERE sc.judge_id = %s ORDER BY sc.submission_id DESC LIMIT 5",
                (user_id,),
            )
            scores = [[r["title"], r["submission_id"], str(r["score"])] for r in cur.fetchall()]
            cur.execute(
                "SELECT a.award_name, t.name AS team_name FROM `Award_Judge` aj "
                "JOIN `Award` a ON a.award_id = aj.award_id JOIN `Team` t ON t.team_id = a.team_id "
                "WHERE aj.judge_id = %s",
                (user_id,),
            )
            awards = [[r["award_name"], r["team_name"]] for r in cur.fetchall()]
            return {
                "summary": {"Scores Submitted": scores_cnt, "Awards Assigned": awards_cnt},
                "sections": [
                    {"title": "Recent Scores", "icon": "fa-star", "columns": ["Project", "Submission ID", "Score"], "rows": scores},
                    {"title": "Assigned Awards", "icon": "fa-trophy", "columns": ["Award", "Team"], "rows": awards},
                ],
            }

        if role == "admin":
            summary = {
                "Total Users": _count(cur, "SELECT COUNT(*) AS cnt FROM `User`"),
                "Teams": _count(cur, "SELECT COUNT(*) AS cnt FROM `Team`"),
                "Projects": _count(cur, "SELECT COUNT(*) AS cnt FROM `Project`"),
                "Incidents": _count(cur, "SELECT COUNT(*) AS cnt FROM `Incident`"),
            }
            cur.execute(
                "SELECT u.id, u.full_name, u.email, u.role AS role_name, COALESCE(v.volunteer_code, '—') AS role_code "
                "FROM `User` u LEFT JOIN `Volunteer` v ON v.volunteer_id = u.id ORDER BY u.id ASC LIMIT 10"
            )
            users = [[r["id"], r["full_name"], r["email"], (r["role_name"] or "Unassigned").title(), r["role_code"]] for r in cur.fetchall()]
            cur.execute(
                "SELECT i.incident_id, i.severity, u.full_name FROM `Incident` i "
                "JOIN `User` u ON u.id = i.reported_by ORDER BY i.incident_id DESC LIMIT 5"
            )
            incidents = [[r["incident_id"], r["severity"], r["full_name"]] for r in cur.fetchall()]
            return {
                "summary": summary,
                "sections": [
                    {"title": "Users Across Roles", "icon": "fa-users-gear", "columns": ["User ID", "Name", "Email", "Role", "Role Code"], "rows": users},
                    {"title": "Recent Incidents", "icon": "fa-shield-halved", "columns": ["Incident ID", "Severity", "Reported By"], "rows": incidents},
                ],
            }

    return {"summary": {}, "sections": []}
