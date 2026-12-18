import os
import pymysql
from flask import Flask, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from db import get_db

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret-key")


# ==========================================
# FEATURE 1: REGISTER, LOGIN & LOGOUT
# ==========================================

@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json()
    full_name = data.get("full_name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    phone_number = data.get("phone_number", "").strip()
    institution = data.get("institution", "").strip()

    if not all([full_name, email, password, phone_number, institution]):
        return jsonify({"error": "All fields are required"}), 400

    password_hash = generate_password_hash(password)

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO `User` (email, full_name, password_hash) VALUES (%s, %s, %s)",
                (email, full_name, password_hash),
            )
            new_user_id = cur.lastrowid

            cur.execute(
                "INSERT INTO Participant (user_id, phone_number, institution) VALUES (%s, %s, %s)",
                (new_user_id, phone_number, institution),
            )
        conn.commit()
        return jsonify({"message": "Participant registered", "user_id": new_user_id}), 201
    except pymysql.err.IntegrityError:
        conn.rollback()
        return jsonify({"error": "Email or phone number already exists"}), 409
    finally:
        conn.close()


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT u.id, u.full_name, u.password_hash,
                   (p.user_id IS NOT NULL) AS is_participant,
                   (a.user_id IS NOT NULL) AS is_admin,
                   (j.user_id IS NOT NULL) AS is_judge,
                   (o.user_id IS NOT NULL) AS is_organizer,
                   (v.user_id IS NOT NULL) AS is_volunteer
            FROM `User` u
            LEFT JOIN Participant p ON u.id = p.user_id
            LEFT JOIN Admin a       ON u.id = a.user_id
            LEFT JOIN Judge j       ON u.id = j.user_id
            LEFT JOIN Organizer o   ON u.id = o.user_id
            LEFT JOIN Volunteer v   ON u.id = v.user_id
            WHERE u.email = %s
            """,
            (email,),
        )
        user = cur.fetchone()
    conn.close()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    roles = [
        role
        for role, flag in [
            ("Participant", user["is_participant"]),
            ("Admin", user["is_admin"]),
            ("Judge", user["is_judge"]),
            ("Organizer", user["is_organizer"]),
            ("Volunteer", user["is_volunteer"]),
        ]
        if flag
    ]

    session["user_id"] = user["id"]
    session["full_name"] = user["full_name"]
    session["roles"] = roles

    return jsonify({
        "message": "Login successful",
        "user_id": user["id"],
        "full_name": user["full_name"],
        "roles": roles,
    }), 200


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logged out"}), 200


# ==========================================
# FEATURE 2: CREATE, VIEW & JOIN TEAMS
# ==========================================

@app.route("/api/teams", methods=["GET"])
def get_teams():
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT t.team_id, t.name, COUNT(p.user_id) AS member_count
            FROM Team t
            LEFT JOIN Participant p ON t.team_id = p.team_id
            GROUP BY t.team_id, t.name
            """
        )
        teams = cur.fetchall()
    conn.close()
    return jsonify(teams), 200


@app.route("/api/teams", methods=["POST"])
def create_team():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    data = request.get_json()
    team_name = data.get("name", "").strip()
    if not team_name:
        return jsonify({"error": "Team name is required"}), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            # Make sure user isn't already in a team
            cur.execute("SELECT team_id FROM Participant WHERE user_id = %s", (session["user_id"],))
            participant = cur.fetchone()
            if not participant:
                return jsonify({"error": "Only participants can create teams"}), 403
            if participant["team_id"] is not None:
                return jsonify({"error": "You are already in a team"}), 400

            # Create team & assign creator as LEAD
            cur.execute("INSERT INTO Team (name) VALUES (%s)", (team_name,))
            team_id = cur.lastrowid

            cur.execute(
                "UPDATE Participant SET team_id = %s, team_role = 'LEAD' WHERE user_id = %s",
                (team_id, session["user_id"]),
            )
        conn.commit()
        return jsonify({"message": "Team created", "team_id": team_id, "role": "LEAD"}), 201
    except pymysql.err.IntegrityError:
        conn.rollback()
        return jsonify({"error": "Team name already exists"}), 409
    finally:
        conn.close()


@app.route("/api/teams/<int:team_id>/join", methods=["POST"])
def join_team(team_id):
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT team_id FROM Participant WHERE user_id = %s", (session["user_id"],))
            participant = cur.fetchone()
            if not participant:
                return jsonify({"error": "Only participants can join teams"}), 403
            if participant["team_id"] is not None:
                return jsonify({"error": "You are already in a team"}), 400

            cur.execute("SELECT team_id FROM Team WHERE team_id = %s", (team_id,))
            if not cur.fetchone():
                return jsonify({"error": "Team not found"}), 404

            cur.execute(
                "UPDATE Participant SET team_id = %s, team_role = 'MEMBER' WHERE user_id = %s",
                (team_id, session["user_id"]),
            )
        conn.commit()
        return jsonify({"message": "Joined team", "team_id": team_id, "role": "MEMBER"}), 200
    finally:
        conn.close()


# ==========================================
# FEATURE 3: CREATE & VIEW PROJECTS
# ==========================================

@app.route("/api/projects", methods=["GET"])
def get_projects():
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT pr.project_id, pr.title, t.name AS team_name,
                   GROUP_CONCAT(pl.programming_language SEPARATOR ', ') AS languages
            FROM Project pr
            JOIN Team t ON pr.team_id = t.team_id
            LEFT JOIN Project_Language pl ON pr.project_id = pl.project_id
            GROUP BY pr.project_id, pr.title, t.name
            """
        )
        projects = cur.fetchall()
    conn.close()
    return jsonify(projects), 200


@app.route("/api/projects", methods=["POST"])
def create_project():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    data = request.get_json()
    title = data.get("title", "").strip()
    languages = data.get("languages", [])  # e.g., ["Python", "SQL"]

    if not title:
        return jsonify({"error": "Project title is required"}), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT team_id FROM Participant WHERE user_id = %s", (session["user_id"],))
            participant = cur.fetchone()
            if not participant or participant["team_id"] is None:
                return jsonify({"error": "You must be in a team to create a project"}), 403

            team_id = participant["team_id"]
            cur.execute(
                "INSERT INTO Project (title, team_id) VALUES (%s, %s)",
                (title, team_id),
            )
            project_id = cur.lastrowid

            for lang in languages:
                lang_clean = lang.strip()
                if lang_clean:
                    cur.execute(
                        "INSERT INTO Project_Language (project_id, programming_language) VALUES (%s, %s)",
                        (project_id, lang_clean),
                    )
        conn.commit()
        return jsonify({"message": "Project created", "project_id": project_id}), 201
    except pymysql.err.IntegrityError:
        conn.rollback()
        return jsonify({"error": "Your team already has a project"}), 409
    finally:
        conn.close()


if __name__ == "__main__":
    app.run(debug=True)