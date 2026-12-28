from flask import flash, redirect, render_template, request, session, url_for

from queries import (
    attend_session,
    create_session,
    delete_session,
    leave_session,
    list_sessions,
    list_sponsors,
    list_venues,
    update_session,
)
from controllers.common import (
    events_access_required,
    organizer_required,
    participant_required,
    validate_csrf,
)


def _parse_optional_int(raw: str, label: str):
    cleaned = raw.strip()
    if not cleaned:
        return None
    if not cleaned.isdigit():
        raise ValueError(f"Invalid {label} selection.")
    return int(cleaned)


def register_routes(app):
    @app.route("/events")
    @events_access_required
    def events():
        role = session["role"]
        search = request.args.get("q", "").strip()
        all_events = []
        event_list = []
        participant_id = session["user_id"] if role == "participant" else None
        try:
            all_events = list_sessions(participant_id=participant_id)
            event_list = list_sessions(search=search, participant_id=participant_id) if search else all_events
        except Exception as exc:
            flash(f"Could not load events: {exc}", "danger")

        scheduled_cnt = sum(1 for e in all_events if e["start_at_str"])
        tba_cnt = len(all_events) - scheduled_cnt
        if role == "organizer":
            summary = {
                "Total Events": len(all_events),
                "Your Events": sum(1 for e in all_events if e["organizer_id"] == session["user_id"]),
                "Scheduled": scheduled_cnt,
                "TBA Date": tba_cnt,
            }
        else:
            summary = {
                "Total Events": len(all_events),
                "Attending": sum(1 for e in all_events if e["is_attending"]),
                "Scheduled": scheduled_cnt,
                "TBA Date": tba_cnt,
            }

        return render_template(
            "events.html",
            events=event_list,
            summary=summary,
            search=search,
            is_organizer=(role == "organizer"),
            is_participant=(role == "participant"),
            current_user_id=session["user_id"],
        )

    @app.route("/events/manage")
    @organizer_required
    def events_manage():
        search = request.args.get("q", "").strip()
        my_events = []
        event_list = []
        venues = []
        sponsors = []
        try:
            my_events = list_sessions(organizer_id=session["user_id"])
            event_list = (
                list_sessions(search=search, organizer_id=session["user_id"]) if search else my_events
            )
            venues = list_venues()
            sponsors = list_sponsors()
        except Exception as exc:
            flash(f"Could not load your events: {exc}", "danger")

        scheduled_cnt = sum(1 for e in my_events if e["start_at_str"])
        summary = {
            "Your Events": len(my_events),
            "Scheduled": scheduled_cnt,
            "TBA Date": len(my_events) - scheduled_cnt,
            "Total Attendees": sum(e["attendee_count"] for e in my_events),
        }

        return render_template(
            "events_manage.html",
            events=event_list,
            summary=summary,
            search=search,
            venues=venues,
            sponsors=sponsors,
        )

    @app.route("/events/create", methods=["POST"])
    @organizer_required
    def event_create():
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("events_manage"))

        try:
            venue_id = _parse_optional_int(request.form.get("venue_id", ""), "venue")
            sponsor_id = _parse_optional_int(request.form.get("sponsor_id", ""), "sponsor")
            created = create_session(
                title=request.form.get("title", ""),
                organizer_id=session["user_id"],
                start_at=request.form.get("start_at", ""),
                venue_id=venue_id,
                new_venue_name=request.form.get("new_venue_name", ""),
                sponsor_id=sponsor_id,
                new_sponsor_name=request.form.get("new_sponsor_name", ""),
            )
        except ValueError as exc:
            flash(str(exc), "warning")
            return redirect(url_for("events_manage"))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("events_manage"))

        flash(f"Created event '{created['title']}' (#{created['session_id']}).", "success")
        return redirect(url_for("events_manage"))

    @app.route("/events/<int:session_id>/edit", methods=["POST"])
    @organizer_required
    def event_edit(session_id: int):
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("events_manage"))

        try:
            venue_id = _parse_optional_int(request.form.get("venue_id", ""), "venue")
            sponsor_id = _parse_optional_int(request.form.get("sponsor_id", ""), "sponsor")
            updated = update_session(
                session_id=session_id,
                organizer_id=session["user_id"],
                title=request.form.get("title", ""),
                start_at=request.form.get("start_at", ""),
                venue_id=venue_id,
                new_venue_name=request.form.get("new_venue_name", ""),
                sponsor_id=sponsor_id,
                new_sponsor_name=request.form.get("new_sponsor_name", ""),
            )
        except (PermissionError, ValueError) as exc:
            flash(str(exc), "warning")
            return redirect(url_for("events_manage", q=request.args.get("q", "")))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("events_manage", q=request.args.get("q", "")))

        if updated:
            flash(f"Updated event #{session_id}.", "success")
        else:
            flash(f"Event #{session_id} was not found.", "warning")
        return redirect(url_for("events_manage", q=request.args.get("q", "")))

    @app.route("/events/<int:session_id>/delete", methods=["POST"])
    @organizer_required
    def event_delete(session_id: int):
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("events_manage"))

        try:
            deleted = delete_session(session_id=session_id, organizer_id=session["user_id"])
        except PermissionError as exc:
            flash(str(exc), "warning")
            return redirect(url_for("events_manage", q=request.args.get("q", "")))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("events_manage", q=request.args.get("q", "")))

        if deleted:
            flash(f"Deleted event #{session_id}.", "success")
        else:
            flash(f"Event #{session_id} was not found.", "warning")
        return redirect(url_for("events_manage", q=request.args.get("q", "")))

    @app.route("/events/<int:session_id>/attend", methods=["POST"])
    @participant_required
    def event_attend(session_id: int):
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("events"))

        try:
            attend_session(participant_id=session["user_id"], session_id=session_id)
        except ValueError as exc:
            flash(str(exc), "warning")
            return redirect(url_for("events", q=request.args.get("q", "")))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("events", q=request.args.get("q", "")))

        flash(f"You are now attending event #{session_id}.", "success")
        return redirect(url_for("events", q=request.args.get("q", "")))

    @app.route("/events/<int:session_id>/leave", methods=["POST"])
    @participant_required
    def event_leave(session_id: int):
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("events"))

        try:
            removed = leave_session(participant_id=session["user_id"], session_id=session_id)
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("events", q=request.args.get("q", "")))

        if removed:
            flash(f"Removed your registration for event #{session_id}.", "success")
        else:
            flash("You were not registered for that event.", "warning")
        return redirect(url_for("events", q=request.args.get("q", "")))
