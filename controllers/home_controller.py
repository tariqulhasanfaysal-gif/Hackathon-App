from flask import flash, render_template, session

from queries import get_role_view
from controllers.common import ROLES, login_required


def register_routes(app):
    @app.route("/home")
    @login_required
    def home():
        role = session["role"]
        role_info = ROLES[role]
        view_data = {"summary": {}, "sections": []}
        try:
            view_data = get_role_view(role, session["user_id"])
        except Exception as exc:
            flash(f"Could not load homepage data: {exc}", "warning")

        return render_template(
            "home.html",
            role_info=role_info,
            user_id=session["user_id"],
            email=session.get("email", ""),
            full_name=session.get("full_name", ""),
            role_code=session.get("role_code"),
            summary=view_data["summary"],
            sections=view_data["sections"],
        )
