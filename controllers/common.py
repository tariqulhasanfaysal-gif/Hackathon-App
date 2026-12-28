import secrets
from functools import wraps
from flask import flash, redirect, request, session, url_for

# Five Hackathon Management Platform roles (mapped to schema.sql tables)
ROLES = {
    "participant": {
        "slug": "participant",
        "title": "Participant",
        "icon": "fa-user-graduate",
        "id_placeholder": "6-digit User ID",
        "description": "Register for events, join teams, submit projects, and attend sessions.",
        "allow_signup": True,
        "actions": [
            {"icon": "fa-users", "title": "My Team", "detail": "View and manage your Team membership."},
            {"icon": "fa-upload", "title": "Submissions", "detail": "Submit repository URLs for your team Project."},
            {"icon": "fa-calendar-days", "title": "Events & Sessions", "detail": "Browse hackathon events and register to attend.", "endpoint": "events"},
            {"icon": "fa-boxes-stacked", "title": "Borrow Hardware", "detail": "View and request hardware items for events you are attending.", "endpoint": "inventory_portal"},
        ],
    },
    "organizer": {
        "slug": "organizer",
        "title": "Organizer",
        "icon": "fa-calendar-check",
        "id_placeholder": "6-digit Organizer ID",
        "description": "Manage venue bookings, sessions, inventory, expenses, and sponsors.",
        "allow_signup": False,
        "actions": [
            {"icon": "fa-calendar-plus", "title": "Manage My Events", "detail": "Create, edit, and delete only the events you created.", "endpoint": "events_manage"},
            {"icon": "fa-calendar-days", "title": "All Events List", "detail": "Browse all events and sessions with venue, date, and sponsor details.", "endpoint": "events"},
            {"icon": "fa-boxes-stacked", "title": "Hardware Inventory", "detail": "Track shared hardware name, quantity available, and unique item ID.", "endpoint": "inventory"},
            {"icon": "fa-right-left", "title": "Borrow Requests", "detail": "Accept or reject participant borrow requests and check returned items back in.", "endpoint": "inventory_borrows"},
            {"icon": "fa-hand-holding-dollar", "title": "Finance", "detail": "Manage Expenses, Sponsors, and Contributions."},
        ],
    },
    "volunteer": {
        "slug": "volunteer",
        "title": "Volunteer",
        "icon": "fa-hands-helping",
        "id_placeholder": "Volunteer ID (e.g. VOL-0001)",
        "description": "View assigned shifts, check in teams, and report incidents.",
        "allow_signup": True,
        "actions": [
            {"icon": "fa-clock", "title": "My Shifts", "detail": "View Volunteer_Shift assignments via Works."},
            {"icon": "fa-qrcode", "title": "Venue Check-In", "detail": "Track team Occupies check-in and check-out times."},
            {"icon": "fa-triangle-exclamation", "title": "Incidents", "detail": "Report and escalate on-site Incidents."},
        ],
    },
    "judge": {
        "slug": "judge",
        "title": "Judge",
        "icon": "fa-gavel",
        "id_placeholder": "6-digit Judge ID",
        "description": "Evaluate project submissions, assign scores, and decide awards.",
        "allow_signup": False,
        "actions": [
            {"icon": "fa-folder-open", "title": "Submissions", "detail": "Review team Project repo URLs and languages."},
            {"icon": "fa-star", "title": "Scores", "detail": "Submit Scores (0–100) for assigned submissions."},
            {"icon": "fa-trophy", "title": "Awards", "detail": "Collaborate on Award_Judge decisions."},
        ],
    },
    "admin": {
        "slug": "admin",
        "title": "Admin",
        "icon": "fa-user-shield",
        "id_placeholder": "6-digit Admin ID",
        "description": "Oversee users, teams, projects, incidents, and platform settings.",
        "allow_signup": False,
        "actions": [
            {"icon": "fa-users-gear", "title": "User Oversight", "detail": "Manage User accounts across all five roles."},
            {"icon": "fa-diagram-project", "title": "Teams & Projects", "detail": "Monitor Team rosters and Project submissions."},
            {"icon": "fa-shield-halved", "title": "Incidents", "detail": "Review reported Incident severities across the event."},
        ],
    },
}


def get_csrf_token() -> str:
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return session["_csrf_token"]


def validate_csrf() -> bool:
    submitted_token = request.form.get("csrf_token", "")
    return bool(submitted_token) and secrets.compare_digest(
        submitted_token, session.get("_csrf_token", "")
    )


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id") or session.get("role") not in ROLES:
            flash("Please log in to view the homepage.", "danger")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def organizer_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id") or session.get("role") not in ROLES:
            flash("Please log in to access the hardware tracker.", "danger")
            return redirect(url_for("login", role="organizer"))
        if session.get("role") != "organizer":
            flash("Only organizers can manage the hardware inventory tracker.", "warning")
            return redirect(url_for("home"))
        return view(*args, **kwargs)

    return wrapped


def events_access_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id") or session.get("role") not in ROLES:
            flash("Please log in to view events.", "danger")
            return redirect(url_for("login"))
        if session.get("role") not in ("participant", "organizer"):
            flash("Only participants and organizers can browse events.", "warning")
            return redirect(url_for("home"))
        return view(*args, **kwargs)

    return wrapped


def participant_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id") or session.get("role") not in ROLES:
            flash("Please log in as a participant.", "danger")
            return redirect(url_for("login", role="participant"))
        if session.get("role") != "participant":
            flash("Only participants can register to attend events.", "warning")
            return redirect(url_for("events"))
        return view(*args, **kwargs)

    return wrapped
