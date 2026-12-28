import secrets
from flask import flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from queries import (
    ROLE_ID_COLUMNS,
    create_user_with_role,
    find_user_by_role_and_identifier,
)
from controllers.common import ROLES
#routing condition match korse,match korle function run korbe

def register_routes(app):
    @app.route("/", methods=["GET", "POST"])
    @app.route("/login", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            submitted_token = request.form.get("csrf_token", "")
            if not submitted_token or not secrets.compare_digest(
                submitted_token, session.get("_csrf_token", "")
            ):
                flash("Invalid or expired form token. Please try again.", "danger")
                return redirect(url_for("login"))


##front end theke input,role, identifier, password alada kortesi using .get
            selected_role = request.form.get("role", "").strip().lower()
            identifier = request.form.get("user_id", "").strip()
            password = request.form.get("password", "")

            if selected_role not in ROLES:
                flash("Please select a valid role button before logging in.", "danger")
                return redirect(url_for("login")) ##bhul hoile login page e back niye jabe

            role_info = ROLES[selected_role]

            if not identifier or len(identifier) > 150:
                flash("Please enter your User ID, Role ID, or Email.", "danger")
                return redirect(url_for("login", role=selected_role))

            if not (8 <= len(password) <= 20):##password choto/ boro hoile
                flash("Password must be between 8 and 20 characters.", "danger")
                return redirect(url_for("login", role=selected_role))

            try:##================user id match kortesi ekhane===================
                user = find_user_by_role_and_identifier(selected_role, identifier)
            except Exception as exc: 
                flash(f"Database error: {exc}", "danger")
                return redirect(url_for("login", role=selected_role))

            if user and check_password_hash(user["password_hash"], password):#check_password_hash ar useer er password er hash niye dp.py te pathay match kore dekhtesi je password match kore kina
                role_code_col = ROLE_ID_COLUMNS.get(selected_role)
                session.clear()##=========session clear kore then temporary save kortese
                session["user_id"] = user["id"]
                session["email"] = user["email"]
                session["full_name"] = user["full_name"]
                session["role"] = selected_role
                session["role_code"] = user.get(role_code_col) if role_code_col else None
                flash(f"Welcome back, {user['full_name']}! Viewing as {role_info['title']}.", "success")
                return redirect(url_for("home"))##successful, so homepage e jacche, home.html e

            flash(f"Role, ID, or password does not match for {role_info['title']}.", "danger")
            return redirect(url_for("login", role=selected_role))

        if session.get("user_id") and session.get("role") in ROLES:
            return redirect(url_for("home"))

        requested_role = request.args.get("role", "participant").strip().lower()
        if requested_role not in ROLES:
            requested_role = "participant"

        return render_template("login.html", selected_role=requested_role)

    @app.route("/logout")
    def logout():
        previous_role = session.get("role")
        session.clear()
        flash("You have been logged out.", "success")
        if previous_role in ROLES:
            return redirect(url_for("login", role=previous_role))
        return redirect(url_for("login"))

    @app.route("/signup", methods=["GET", "POST"])##signup theke match kortese
    def signup():
        allowed_signup_roles = ("participant", "volunteer")

        if request.method == "POST":
            submitted_token = request.form.get("csrf_token", "")
            if not submitted_token or not secrets.compare_digest(
                submitted_token, session.get("_csrf_token", "")
            ):
                flash("Invalid or expired form token. Please try again.", "danger")
                return redirect(url_for("signup"))

            selected_role = request.form.get("role", "participant").strip().lower()
            requested_id_raw = request.form.get("user_id", "").strip()
            full_name = request.form.get("full_name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            phone_number = request.form.get("phone_number", "").strip()
            institution = request.form.get("institution", "").strip()
            volunteer_id = request.form.get("volunteer_id", "").strip()

            requested_user_id = None
            if requested_id_raw:
                if not (requested_id_raw.isdigit() and len(requested_id_raw) == 6 and not requested_id_raw.startswith("0")):
                    flash("User ID must be a 6-digit number between 100000 and 999999.", "warning")
                    return redirect(url_for("signup", role=selected_role))
                requested_user_id = int(requested_id_raw)

            if selected_role not in allowed_signup_roles:
                flash("Self-registration is only available for participant or volunteer.", "danger")
                return redirect(url_for("signup"))

            if not full_name or len(full_name) > 120:
                flash("Full name is required (max 120 characters).", "danger")
                return redirect(url_for("signup", role=selected_role))

            if not email or "@" not in email or len(email) > 150:
                flash("A valid email address is required.", "danger")
                return redirect(url_for("signup", role=selected_role))

            if not (8 <= len(password) <= 20):
                flash("Password must be between 8 and 20 characters.", "danger")
                return redirect(url_for("signup", role=selected_role))

            if selected_role == "participant" and (not phone_number or not institution):
                flash("Participants must provide both phone number and institution.", "danger")
                return redirect(url_for("signup", role=selected_role))

            try:
                created = create_user_with_role(#db.py te jeye database e save kortesi
                    role=selected_role,
                    email=email,
                    full_name=full_name,
                    password=password,
                    phone_number=phone_number,
                    institution=institution,
                    volunteer_id=volunteer_id,
                    requested_user_id=requested_user_id,
                )
            except ValueError as exc:
                flash(str(exc), "warning")
                return redirect(url_for("signup", role=selected_role))
            except Exception as exc:
                flash(f"Database error: {exc}", "danger")
                return redirect(url_for("signup", role=selected_role))

            flash(
                f"Account created! Your User ID is {created['id']}. Please sign in as {ROLES[selected_role]['title']}.",
                "success",
            )
            return redirect(url_for("login", role=selected_role))

        requested_role = request.args.get("role", "participant").strip().lower()
        if requested_role not in allowed_signup_roles:
            requested_role = "participant"

        return render_template(
            "signup.html",
            selected_role=requested_role,
            signup_roles={k: ROLES[k] for k in allowed_signup_roles},
        )

    @app.route("/forgot-password")
    def forgot_password():
        role = request.args.get("role", "participant").strip().lower()
        role_info = ROLES.get(role, ROLES["participant"])
        return render_template(
            "placeholder_auth.html",
            page_title="Forgot Password",
            heading="Reset Password",
            message=(
                f"Password reset for {role_info['title']} is not wired up yet. "
                "Connect your email/token reset workflow to update `User`.password_hash."
            ),
            role_info=role_info,
        )
