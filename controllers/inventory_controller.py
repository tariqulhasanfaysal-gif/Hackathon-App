from flask import flash, redirect, render_template, request, session, url_for

from queries import (
    create_inventory_item,
    delete_inventory_item,
    get_inventory_item,
    list_inventory_items,
    update_inventory_item,
)
from controllers.common import organizer_required, validate_csrf


def register_routes(app):
    @app.route("/inventory")
    @organizer_required
    def inventory():
        search = request.args.get("q", "").strip()
        my_items = []
        items = []
        try:
            my_items = list_inventory_items(organizer_id=session["user_id"])
            items = list_inventory_items(search, organizer_id=session["user_id"]) if search else my_items
        except Exception as exc:
            flash(f"Could not load hardware inventory: {exc}", "danger")

        summary = {
            "Your Items": len(my_items),
            "Your Total Units": sum(i["quantity_available"] for i in my_items),
            "Low Stock (≤ 5)": sum(1 for i in my_items if 0 < i["quantity_available"] <= 5),
            "Out of Stock": sum(1 for i in my_items if i["quantity_available"] == 0),
        }
        return render_template(
            "inventory.html",
            items=items,
            summary=summary,
            search=search,
        )
##inventory_all e jacche 
    @app.route("/inventory/all")
    @organizer_required
    def inventory_all():
        search = request.args.get("q", "").strip()
        all_items = []
        items = []
        try:
            all_items = list_inventory_items()
            items = list_inventory_items(search) if search else all_items
        except Exception as exc:
            flash(f"Could not load all inventory items: {exc}", "danger")

        summary = {
            "Unique Items": len(all_items),
            "Managed by You": sum(1 for i in all_items if i["organizer_id"] == session["user_id"]),#amar session id organizer id hishabe thakle eta amar item
            "Total Units": sum(i["quantity_available"] for i in all_items),
            "Low Stock (≤ 5)": sum(1 for i in all_items if 0 < i["quantity_available"] <= 5),
            "Out of Stock": sum(1 for i in all_items if i["quantity_available"] == 0),
        }
        return render_template(
            "inventory_all.html",#abar inventory all e jacche
            items=items,
            summary=summary,
            search=search,
            current_user_id=session["user_id"],
        )

    @app.route("/inventory/add", methods=["POST"])
    @organizer_required
    def inventory_add():
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("inventory"))

        item_id_raw = request.form.get("item_id", "").strip()
        name = request.form.get("name", "").strip()
        qty_raw = request.form.get("quantity_available", "").strip()

        requested_item_id = None
        if item_id_raw:
            if not (item_id_raw.isdigit() and len(item_id_raw) == 6 and not item_id_raw.startswith("0")):
                flash("Item ID must be a 6-digit number between 100000 and 999999.", "warning")
                return redirect(url_for("inventory"))
            requested_item_id = int(item_id_raw)

        try:
            qty = int(qty_raw)
        except ValueError:
            flash("Quantity available must be a whole number (0 or greater).", "warning")
            return redirect(url_for("inventory"))

        try:
            created = create_inventory_item(
                name=name,
                quantity_available=qty,
                organizer_id=session["user_id"],
                requested_item_id=requested_item_id,
            )
        except ValueError as exc:
            flash(str(exc), "warning")
            return redirect(url_for("inventory"))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("inventory"))

        flash(
            f"Added '{created['name']}' (Item ID #{created['item_id']}, Qty: {created['quantity_available']}).",
            "success",
        )
        return redirect(url_for("inventory"))

    @app.route("/inventory/<int:item_id>/update", methods=["POST"])
    @organizer_required
    def inventory_update(item_id: int):
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("inventory"))

        name = request.form.get("name")
        qty_raw = request.form.get("quantity_available", "").strip()
        delta_raw = request.form.get("delta", "").strip()

        qty = None
        try:
            if delta_raw:
                delta = int(delta_raw)
                current = get_inventory_item(item_id)
                if not current:
                    flash(f"Item ID #{item_id} was not found.", "warning")
                    return redirect(url_for("inventory"))
                if current["organizer_id"] != session["user_id"]:
                    flash("You can only edit hardware items you added.", "warning")
                    return redirect(url_for("inventory", q=request.args.get("q", "")))
                qty = max(0, current["quantity_available"] + delta)
            elif qty_raw != "":
                qty = int(qty_raw)
        except ValueError:
            flash("Quantity available must be a whole number (0 or greater).", "warning")
            return redirect(url_for("inventory"))

        try:
            updated = update_inventory_item(
                item_id=item_id,
                organizer_id=session["user_id"],
                name=name,
                quantity_available=qty,
            )
        except PermissionError as exc:
            flash(str(exc), "warning")
            return redirect(url_for("inventory", q=request.args.get("q", "")))
        except ValueError as exc:
            flash(str(exc), "warning")
            return redirect(url_for("inventory"))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("inventory"))

        if updated:
            flash(f"Updated hardware item #{item_id}.", "success")
        else:
            flash(f"No changes saved for item #{item_id}.", "warning")
        return redirect(url_for("inventory", q=request.args.get("q", "")))

    @app.route("/inventory/<int:item_id>/delete", methods=["POST"])
    @organizer_required
    def inventory_delete(item_id: int):
        if not validate_csrf():
            flash("Invalid or expired form token. Please try again.", "danger")
            return redirect(url_for("inventory"))

        try:
            deleted = delete_inventory_item(item_id, organizer_id=session["user_id"])
        except PermissionError as exc:
            flash(str(exc), "warning")
            return redirect(url_for("inventory", q=request.args.get("q", "")))
        except Exception as exc:
            flash(f"Database error: {exc}", "danger")
            return redirect(url_for("inventory", q=request.args.get("q", "")))

        if deleted:
            flash(f"Removed hardware item #{item_id}.", "success")
        else:
            flash(f"Item ID #{item_id} was not found.", "warning")
        return redirect(url_for("inventory", q=request.args.get("q", "")))
