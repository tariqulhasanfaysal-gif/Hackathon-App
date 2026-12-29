from flask import Blueprint, request, jsonify, session
from db import get_db

judging_bp = Blueprint("judging", __name__)


@judging_bp.route("/api/submissions", methods=["GET"])
def get_submissions():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT sb.submission_id, sb.repo_url, pr.title AS project_title,
                       t.name AS team_name, COUNT(sc.judge_id) AS judge_count,
                       ROUND(AVG(sc.score), 2) AS avg_score
                FROM Submission sb
                JOIN Project pr ON sb.project_id = pr.project_id
                JOIN Team t ON pr.team_id = t.team_id
                LEFT JOIN Score sc ON sb.submission_id = sc.submission_id
                GROUP BY sb.submission_id, sb.repo_url, pr.title, t.name
                ORDER BY sb.submission_id
                """
            )
            submissions = cur.fetchall()
        for sb in submissions:
            sb["avg_score"] = float(sb["avg_score"]) if sb["avg_score"] is not None else None
        return jsonify(submissions), 200
    finally:
        conn.close()


@judging_bp.route("/api/submissions", methods=["POST"])
def create_submission():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    data = request.get_json() or {}
    repo_url = str(data.get("repo_url", "")).strip()
    if not repo_url:
        return jsonify({"error": "repo_url is required"}), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT team_id FROM Participant WHERE user_id = %s", (session["user_id"],))
            participant = cur.fetchone()
            if not participant or participant["team_id"] is None:
                return jsonify({"error": "You must be in a team to submit"}), 403

            cur.execute("SELECT project_id FROM Project WHERE team_id = %s", (participant["team_id"],))
            project = cur.fetchone()
            if not project:
                return jsonify({"error": "Create a project before submitting"}), 404

            cur.execute(
                "INSERT INTO Submission (repo_url, project_id) VALUES (%s, %s)",
                (repo_url, project["project_id"]),
            )
            submission_id = cur.lastrowid
        conn.commit()
        return jsonify({"message": "Submission created", "submission_id": submission_id}), 201
    finally:
        conn.close()


@judging_bp.route("/api/submissions/<int:submission_id>/score", methods=["POST"])
def score_submission(submission_id):
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    data = request.get_json() or {}
    try:
        score = float(data.get("score"))
    except (TypeError, ValueError):
        return jsonify({"error": "Valid numeric score is required"}), 400

    if not (0 <= score <= 100):
        return jsonify({"error": "Score must be between 0 and 100"}), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT user_id FROM Judge WHERE user_id = %s", (session["user_id"],))
            if not cur.fetchone():
                return jsonify({"error": "Only judges can score submissions"}), 403

            cur.execute("SELECT submission_id FROM Submission WHERE submission_id = %s", (submission_id,))
            if not cur.fetchone():
                return jsonify({"error": "Submission not found"}), 404

            cur.execute(
                """
                INSERT INTO Score (judge_id, submission_id, score)
                VALUES (%s, %s, %s)
                ON DUPLICATE KEY UPDATE score = VALUES(score)
                """,
                (session["user_id"], submission_id, score),
            )
        conn.commit()
        return jsonify({"message": "Score saved", "submission_id": submission_id, "score": score}), 200
    finally:
        conn.close()


@judging_bp.route("/api/leaderboard", methods=["GET"])
def get_leaderboard():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT t.team_id, t.name AS team_name, pr.title AS project_title,
                       sb.submission_id, COUNT(sc.judge_id) AS judge_count,
                       ROUND(AVG(sc.score), 2) AS avg_score
                FROM Submission sb
                JOIN Project pr ON sb.project_id = pr.project_id
                JOIN Team t ON pr.team_id = t.team_id
                LEFT JOIN Score sc ON sb.submission_id = sc.submission_id
                GROUP BY t.team_id, t.name, pr.title, sb.submission_id
                ORDER BY AVG(sc.score) IS NULL, avg_score DESC
                """
            )
            rows = cur.fetchall()
        for r in rows:
            r["avg_score"] = float(r["avg_score"]) if r["avg_score"] is not None else None
        return jsonify(rows), 200
    finally:
        conn.close()
