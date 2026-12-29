import pymysql
from flask import Blueprint, request, jsonify, session
from db import get_db

awards_bp = Blueprint("awards", __name__)


def _is_organizer(cur, user_id):
    cur.execute("SELECT user_id FROM Organizer WHERE user_id = %s", (user_id,))
    return cur.fetchone() is not None


@awards_bp.route("/api/awards", methods=["GET"])
def get_awards():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT a.award_id, a.award_name, t.name AS team_name,
                       GROUP_CONCAT(u.full_name SEPARATOR ', ') AS judges
                FROM Award a
                JOIN Team t ON a.team_id = t.team_id
                LEFT JOIN Award_Judge aj ON a.award_id = aj.award_id
                LEFT JOIN `User` u ON aj.judge_id = u.id
                GROUP BY a.award_id, a.award_name, t.name
                ORDER BY a.award_id
                """
            )
            awards = cur.fetchall()
        return jsonify(awards), 200
    finally:
        conn.close()


@awards_bp.route("/api/awards", methods=["POST"])
def create_award():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    data = request.get_json() or {}
    award_name = str(data.get("award_name", "")).strip()
    team_id = data.get("team_id")
    if not award_name or not team_id:
        return jsonify({"error": "award_name and team_id are required"}), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            if not _is_organizer(cur, session["user_id"]):
                return jsonify({"error": "Only organizers can declare awards"}), 403
            cur.execute("SELECT team_id FROM Team WHERE team_id = %s", (team_id,))
            if not cur.fetchone():
                return jsonify({"error": "Team not found"}), 404
            cur.execute(
                "INSERT INTO Award (award_name, team_id) VALUES (%s, %s)",
                (award_name, team_id),
            )
            award_id = cur.lastrowid
        conn.commit()
        return jsonify({"message": "Award declared", "award_id": award_id}), 201
    finally:
        conn.close()


@awards_bp.route("/api/awards/<int:award_id>/judges", methods=["POST"])
def assign_award_judge(award_id):
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    data = request.get_json() or {}
    judge_id = data.get("judge_id")
    if not judge_id:
        return jsonify({"error": "judge_id is required"}), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            if not _is_organizer(cur, session["user_id"]):
                return jsonify({"error": "Only organizers can assign judges"}), 403
            cur.execute("SELECT award_id FROM Award WHERE award_id = %s", (award_id,))
            if not cur.fetchone():
                return jsonify({"error": "Award not found"}), 404
            cur.execute("SELECT user_id FROM Judge WHERE user_id = %s", (judge_id,))
            if not cur.fetchone():
                return jsonify({"error": "Judge not found"}), 404
            cur.execute(
                "INSERT INTO Award_Judge (award_id, judge_id) VALUES (%s, %s)",
                (award_id, judge_id),
            )
        conn.commit()
        return jsonify({"message": "Judge assigned to award"}), 201
    except pymysql.err.IntegrityError:
        conn.rollback()
        return jsonify({"error": "Judge is already assigned to this award"}), 409
    finally:
        conn.close()


@awards_bp.route("/api/certificates", methods=["GET"])
def get_certificates():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    conn = get_db()
    try:
        with conn.cursor() as cur:
            if _is_organizer(cur, session["user_id"]):
                cur.execute(
                    """
                    SELECT c.certificate_id, c.participant_id, u.full_name
                    FROM Certificate c
                    JOIN `User` u ON c.participant_id = u.id
                    ORDER BY c.certificate_id
                    """
                )
            else:
                cur.execute(
                    """
                    SELECT c.certificate_id, c.participant_id, u.full_name
                    FROM Certificate c
                    JOIN `User` u ON c.participant_id = u.id
                    WHERE c.participant_id = %s
                    """,
                    (session["user_id"],),
                )
            certificates = cur.fetchall()
        return jsonify(certificates), 200
    finally:
        conn.close()


@awards_bp.route("/api/certificates", methods=["POST"])
def issue_certificate():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    data = request.get_json() or {}
    participant_id = data.get("participant_id")
    if not participant_id:
        return jsonify({"error": "participant_id is required"}), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            if not _is_organizer(cur, session["user_id"]):
                return jsonify({"error": "Only organizers can issue certificates"}), 403
            cur.execute("SELECT user_id FROM Participant WHERE user_id = %s", (participant_id,))
            if not cur.fetchone():
                return jsonify({"error": "Participant not found"}), 404
            cur.execute(
                "INSERT INTO Certificate (participant_id) VALUES (%s)",
                (participant_id,),
            )
            certificate_id = cur.lastrowid
        conn.commit()
        return jsonify({"message": "Certificate issued", "certificate_id": certificate_id}), 201
    finally:
        conn.close()
