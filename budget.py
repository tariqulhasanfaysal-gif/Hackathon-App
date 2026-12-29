import pymysql
from flask import Blueprint, request, jsonify, session
from db import get_db

budget_bp = Blueprint("budget", __name__)


def _is_organizer(cur, user_id):
    cur.execute("SELECT user_id FROM Organizer WHERE user_id = %s", (user_id,))
    return cur.fetchone() is not None


@budget_bp.route("/api/sponsors", methods=["GET"])
def get_sponsors():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT s.sponsor_id, s.name,
                       COALESCE(SUM(c.amount), 0) AS total_contributed
                FROM Sponsor s
                LEFT JOIN Contribution c ON s.sponsor_id = c.sponsor_id
                GROUP BY s.sponsor_id, s.name
                ORDER BY s.name
                """
            )
            sponsors = cur.fetchall()
        for s in sponsors:
            s["total_contributed"] = float(s["total_contributed"])
        return jsonify(sponsors), 200
    finally:
        conn.close()


@budget_bp.route("/api/sponsors", methods=["POST"])
def add_sponsor():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    data = request.get_json() or {}
    name = str(data.get("name", "")).strip()
    if not name:
        return jsonify({"error": "Sponsor name is required"}), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            if not _is_organizer(cur, session["user_id"]):
                return jsonify({"error": "Only organizers can add sponsors"}), 403
            cur.execute(
                "INSERT INTO Sponsor (name, organizer_id) VALUES (%s, %s)",
                (name, session["user_id"]),
            )
            sponsor_id = cur.lastrowid
        conn.commit()
        return jsonify({"message": "Sponsor added", "sponsor_id": sponsor_id}), 201
    except pymysql.err.IntegrityError:
        conn.rollback()
        return jsonify({"error": "Sponsor already exists"}), 409
    finally:
        conn.close()


@budget_bp.route("/api/contributions", methods=["POST"])
def add_contribution():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    data = request.get_json() or {}
    sponsor_id = data.get("sponsor_id")
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Valid amount is required"}), 400

    if not sponsor_id or amount <= 0:
        return jsonify({"error": "sponsor_id and positive amount are required"}), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            if not _is_organizer(cur, session["user_id"]):
                return jsonify({"error": "Only organizers can record contributions"}), 403
            cur.execute("SELECT sponsor_id FROM Sponsor WHERE sponsor_id = %s", (sponsor_id,))
            if not cur.fetchone():
                return jsonify({"error": "Sponsor not found"}), 404
            cur.execute(
                "INSERT INTO Contribution (amount, sponsor_id) VALUES (%s, %s)",
                (amount, sponsor_id),
            )
            contribution_id = cur.lastrowid
        conn.commit()
        return jsonify({"message": "Contribution recorded", "contribution_id": contribution_id}), 201
    finally:
        conn.close()


@budget_bp.route("/api/expenses", methods=["POST"])
def add_expense():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    data = request.get_json() or {}
    try:
        amount = float(data.get("amount", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Valid amount is required"}), 400

    if amount <= 0:
        return jsonify({"error": "Amount must be greater than 0"}), 400

    conn = get_db()
    try:
        with conn.cursor() as cur:
            if not _is_organizer(cur, session["user_id"]):
                return jsonify({"error": "Only organizers can record expenses"}), 403
            cur.execute(
                "INSERT INTO Expense (amount, organizer_id) VALUES (%s, %s)",
                (amount, session["user_id"]),
            )
            expense_id = cur.lastrowid
        conn.commit()
        return jsonify({"message": "Expense recorded", "expense_id": expense_id}), 201
    finally:
        conn.close()


@budget_bp.route("/api/budget", methods=["GET"])
def get_budget():
    if "user_id" not in session:
        return jsonify({"error": "Login required"}), 401

    conn = get_db()
    try:
        with conn.cursor() as cur:
            if not _is_organizer(cur, session["user_id"]):
                return jsonify({"error": "Only organizers can view the budget"}), 403
            cur.execute("SELECT COALESCE(SUM(amount), 0) AS total FROM Contribution")
            total_contributions = float(cur.fetchone()["total"])
            cur.execute("SELECT COALESCE(SUM(amount), 0) AS total FROM Expense")
            total_expenses = float(cur.fetchone()["total"])
            cur.execute("SELECT expense_id, amount, organizer_id FROM Expense ORDER BY expense_id")
            expenses = cur.fetchall()
        for e in expenses:
            e["amount"] = float(e["amount"])
        return jsonify({
            "total_contributions": total_contributions,
            "total_expenses": total_expenses,
            "balance": round(total_contributions - total_expenses, 2),
            "expenses": expenses,
        }), 200
    finally:
        conn.close()
