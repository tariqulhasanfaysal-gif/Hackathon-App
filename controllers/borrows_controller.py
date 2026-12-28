from flask import flash, redirect, render_template, request, session, url_for

from queries import (
    approve_borrow_request,
    cancel_borrow_request,
    checkin_inventory_item,
    list_borrows,
    list_inventory_items,
    list_sessions,
    reject_borrow_request,
    request_borrow_item,
)
from controllers.common import organizer_required, participant_required, validate_csrf


def register_routes(app):
    @app.route("/inventory/portal")
    @participant_required
    def inventory_portal():
        selected_session_raw = request.args.get("session_id", "").strip()
        selected_event = None
        event_items = []
        attending_events = []
        my_borrows = []
        borrows_by_item = {}
        try:
            all_events = list_sessions(participant_id=session["user_id"])
            attending_events = [e for e in all_events if e["is_attending"]]
            my_borrows = list_borrows(participant_id=session["user_id"])
            borrows_by_item = {b["item_id"]: b for b in my_borrows}

            if selected_session_raw.isdigit():
                sid = int(selected_session_raw)
                selected_event = next((e for e in attending_events if e["session_id"] == sid), None)
                if not selected_event:
                    flash("You can only view event inventory for events you are attending.", "warning")
            elif attending_events:
                selected_event = attending_events[0]

            if selected_event:
                event_items = list_inventory_items(organizer_id=selected_event["organizer_id"])
        except Exception as exc:
            flash(f"Could not load inventory portal: {exc}", "danger")

        summary = {
            "Events Attending": len(attending_events),
            "Pending Requests": sum(1 for b in my_borrows if b["status"] == "PENDING"),
            "Currently Borrowed": sum(1 for b in my_borrows if b["status"] == "APPROVED"),
            "Returned": sum(1 for b in my_borrows if b["status"] == "RETURNED"),
        }
        return render_template(
            "inventory_portal.html",
            attending_events=attending_events,
            selected_event=selected_event,
            event_items=event_items,
            my_borrows=my_borrows,
            borrows_by_item=borrows_by_item,
            summary=summary,
        )

    @app.route("/inventory/request", methods=["POST"])
    @participant_required
    def inventory_request():
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("inventory_portal"))

        session_raw = request.form.get("session_id", "").strip()
        item_raw = request.form.get("item_id", "").strip()
        qty_raw = request.form.get("quantity", "").strip()

        if not session_raw.isdigit() or not item_raw.isdigit():
            flash("Invalid borrow request.", "warning")
            return redirect(url_for("inventory_portal"))

        try:
            qty = int(qty_raw)
        except ValueError:
            flash("Quantity must be a whole number of at least 1.", "warning")
            return redirect(url_for("inventory_portal", session_id=session_raw))

        try:
            result = request_borrow_item(
                participant_id=session["user_id"],
                session_id=int(session_raw),
                item_id=int(item_raw),
                quantity=qty,
            )
        except (PermissionError, ValueError) as exc:
            flash(str(exc), "warning")
            return redirect(url_for("inventory_portal", session_id=session_raw))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("inventory_portal", session_id=session_raw))

        flash(
            f"Requested {result['quantity']}x '{result['item_name']}' (#{result['item_id']}) "
            f"for event '{result['event_title']}'. Waiting for organizer approval.",
            "success",
        )
        return redirect(url_for("inventory_portal", session_id=session_raw))

    @app.route("/inventory/request/cancel", methods=["POST"])
    @participant_required
    def inventory_request_cancel():
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("inventory_portal"))

        item_raw = request.form.get("item_id", "").strip()
        session_raw = request.form.get("session_id", "").strip()
        if not item_raw.isdigit():
            flash("Invalid cancel request.", "warning")
            return redirect(url_for("inventory_portal"))

        try:
            cancelled = cancel_borrow_request(session["user_id"], int(item_raw))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("inventory_portal", session_id=session_raw or None))

        if cancelled:
            flash(f"Cancelled your pending borrow request for item #{item_raw}.", "success")
        else:
            flash("Pending request was not found.", "warning")
        return redirect(url_for("inventory_portal", session_id=session_raw or None))

    @app.route("/inventory/borrows")
    @organizer_required
    def inventory_borrows():
        search = request.args.get("q", "").strip()
        my_items = []
        all_my_borrows = []
        pending_requests = []
        approved_borrows = []
        history_borrows = []
        try:
            my_items = list_inventory_items(organizer_id=session["user_id"])
            all_my_borrows = list_borrows(organizer_id=session["user_id"])
            filtered = (
                list_borrows(organizer_id=session["user_id"], search=search) if search else all_my_borrows
            )
            pending_requests = [b for b in filtered if b["status"] == "PENDING"]
            approved_borrows = [b for b in filtered if b["status"] == "APPROVED"]
            history_borrows = [b for b in filtered if b["status"] in ("REJECTED", "RETURNED")]
        except Exception as exc:
            flash(f"Could not load borrow requests: {exc}", "danger")

        summary = {
            "Pending Requests": sum(1 for b in all_my_borrows if b["status"] == "PENDING"),
            "Active Borrows": sum(1 for b in all_my_borrows if b["status"] == "APPROVED"),
            "Participants Borrowing": len(
                {b["participant_id"] for b in all_my_borrows if b["status"] == "APPROVED"}
            ),
            "Your Available Items": sum(1 for i in my_items if i["quantity_available"] > 0),
        }
        return render_template(
            "borrows.html",
            pending_requests=pending_requests,
            approved_borrows=approved_borrows,
            history_borrows=history_borrows,
            summary=summary,
            search=search,
        )

    @app.route("/inventory/borrows/approve", methods=["POST"])
    @organizer_required
    def inventory_borrow_approve():
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("inventory_borrows"))

        participant_raw = request.form.get("participant_id", "").strip()
        item_raw = request.form.get("item_id", "").strip()
        if not participant_raw.isdigit() or not item_raw.isdigit():
            flash("Invalid approval request.", "warning")
            return redirect(url_for("inventory_borrows"))

        try:
            result = approve_borrow_request(
                participant_id=int(participant_raw),
                item_id=int(item_raw),
                organizer_id=session["user_id"],
            )
        except (PermissionError, ValueError) as exc:
            flash(str(exc), "warning")
            return redirect(url_for("inventory_borrows", q=request.args.get("q", "")))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("inventory_borrows", q=request.args.get("q", "")))

        flash(
            f"Approved {result['quantity']}x '{result['item_name']}' (#{result['item_id']}) for "
            f"{result['participant_name']} (#{result['participant_id']}). "
            f"Remaining qty: {result['quantity_available']}.",
            "success",
        )
        return redirect(url_for("inventory_borrows", q=request.args.get("q", "")))

    @app.route("/inventory/borrows/reject", methods=["POST"])
    @organizer_required
    def inventory_borrow_reject():
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("inventory_borrows"))

        participant_raw = request.form.get("participant_id", "").strip()
        item_raw = request.form.get("item_id", "").strip()
        if not participant_raw.isdigit() or not item_raw.isdigit():
            flash("Invalid reject request.", "warning")
            return redirect(url_for("inventory_borrows"))

        try:
            result = reject_borrow_request(
                participant_id=int(participant_raw),
                item_id=int(item_raw),
                organizer_id=session["user_id"],
            )
        except PermissionError as exc:
            flash(str(exc), "warning")
            return redirect(url_for("inventory_borrows", q=request.args.get("q", "")))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("inventory_borrows", q=request.args.get("q", "")))

        if result:
            flash(
                f"Rejected borrow request for {result['quantity']}x '{result['item_name']}' "
                f"(#{result['item_id']}) from {result['participant_name']}.",
                "success",
            )
        else:
            flash("Pending borrow request was not found.", "warning")
        return redirect(url_for("inventory_borrows", q=request.args.get("q", "")))

    @app.route("/inventory/borrows/checkin", methods=["POST"])
    @organizer_required
    def inventory_checkin():
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("inventory_borrows"))

        participant_raw = request.form.get("participant_id", "").strip()
        item_raw = request.form.get("item_id", "").strip()

        if not participant_raw.isdigit() or not item_raw.isdigit():
            flash("Invalid check-in request.", "warning")
            return redirect(url_for("inventory_borrows"))

        try:
            result = checkin_inventory_item(
                participant_id=int(participant_raw),
                item_id=int(item_raw),
                organizer_id=session["user_id"],
            )
        except PermissionError as exc:
            flash(str(exc), "warning")
            return redirect(url_for("inventory_borrows", q=request.args.get("q", "")))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("inventory_borrows", q=request.args.get("q", "")))

        if result:
            flash(
                f"Checked in {result['quantity']}x '{result['item_name']}' (#{result['item_id']}) from "
                f"{result['participant_name']} (#{result['participant_id']}). "
                f"Available qty: {result['quantity_available']}.",
                "success",
            )
        else:
            flash("Active approved borrow record was not found.", "warning")
        return redirect(url_for("inventory_borrows", q=request.args.get("q", "")))
