"""Seed sample accounts into MySQL hackathon_db matching schema.sql.

Usage:
    python seed.py
"""

from db import get_db
from queries import generate_unique_item_id, generate_unique_user_id, hash_password


SAMPLE_INVENTORY = [
    ("Arduino Starter Kit", 12),
    ("Power Strip", 20),
    ("HDMI Cable", 15),
    ("Raspberry Pi 5", 8),
]

SAMPLE_VENUES = ["Main Hall A", "Lab Room 204", "Innovation Auditorium"]
SAMPLE_SPONSORS = [
    ("TechNova Labs", 5000.00),
    ("CloudPeak Systems", 3500.00),
]


SAMPLE_USERS = [
    {
        "role": "participant",
        "email": "participant@hackathon.edu",
        "full_name": "Alex Participant",
        "password": "partpass1",
        "phone_number": "+8801700000001",
        "institution": "Demo University",
    },
    {
        "role": "organizer",
        "email": "organizer@hackathon.edu",
        "full_name": "Maya Organizer",
        "password": "orgnpass1",
        "department": "Events & Operations",
    },
    {
        "role": "organizer",
        "email": "organizer2@hackathon.edu",
        "full_name": "Rafi Organizer",
        "password": "orgnpass2",
        "department": "Logistics",
    },
    {
        "role": "volunteer",
        "email": "volunteer@hackathon.edu",
        "full_name": "Sam Volunteer",
        "password": "volnpass1",
        "volunteer_code": "VOL-0001",
    },
    {
        "role": "judge",
        "email": "judge@hackathon.edu",
        "full_name": "Dr. Jordan Judge",
        "password": "judgpass1",
        "organization": "TechCorp",
        "expertise": "Software Architecture",
    },
    {
        "role": "judge",
        "email": "judge2@hackathon.edu",
        "full_name": "Dr. Nadia Rahman",
        "password": "judgpass2",
        "organization": "AI Research Lab",
        "expertise": "AI & Systems",
    },
    {
        "role": "admin",
        "email": "admin@hackathon.edu",
        "full_name": "Taylor Admin",
        "password": "admnpass1",
        "admin_name": "Taylor Admin",
    },
    {
        "role": "admin",
        "email": "admin2@hackathon.edu",
        "full_name": "Arif Hossain",
        "password": "admnpass2",
        "admin_name": "Arif Hossain",
    },
]


def main():
    conn = get_db()
    try:
        with conn.cursor() as cur:
            for user in SAMPLE_USERS:
                email = user["email"].lower()
                role = user["role"]
                cur.execute("SELECT id FROM `User` WHERE LOWER(email) = %s", (email,))
                existing = cur.fetchone()
                if existing:
                    print(f"Skipping existing user: {email}")
                    continue

                user_id = generate_unique_user_id(cur)
                cur.execute(
                    "INSERT INTO `User` (id, email, full_name, password_hash, role) VALUES (%s, %s, %s, %s, %s)",
                    (user_id, email, user["full_name"], hash_password(user["password"]), role),
                )

                if role == "participant":
                    cur.execute(
                        "INSERT INTO `Participant` (user_id, phone_number, institution) VALUES (%s, %s, %s)",
                        (user_id, user["phone_number"], user["institution"]),
                    )
                elif role == "organizer":
                    cur.execute(
                        "INSERT INTO `Organizer` (Organizer_id, department) VALUES (%s, %s)",
                        (user_id, user.get("department")),
                    )
                elif role == "volunteer":
                    cur.execute(
                        "INSERT INTO `Volunteer` (volunteer_id, volunteer_code) VALUES (%s, %s)",
                        (user_id, user.get("volunteer_code")),
                    )
                elif role == "judge":
                    cur.execute(
                        "INSERT INTO `Judge` (judge_id, organization, expertise) VALUES (%s, %s, %s)",
                        (user_id, user.get("organization"), user.get("expertise")),
                    )
                elif role == "admin":
                    cur.execute(
                        "INSERT INTO `Admin` (Admin_id, admin_name) VALUES (%s, %s)",
                        (user_id, user.get("admin_name") or user["full_name"]),
                    )
                print(f"Created {role} (ID {user_id}): {email}")

            cur.execute("SELECT COUNT(*) AS cnt FROM `Inventory_Item`")
            if cur.fetchone()["cnt"] == 0:
                cur.execute("SELECT Organizer_id FROM `Organizer` ORDER BY Organizer_id ASC LIMIT 1")
                org = cur.fetchone()
                if org:
                    for item_name, qty in SAMPLE_INVENTORY:
                        item_id = generate_unique_item_id(cur)
                        cur.execute(
                            "INSERT INTO `Inventory_Item` (item_id, name, quantity_available, organizer_id) "
                            "VALUES (%s, %s, %s, %s)",
                            (item_id, item_name, qty, org["Organizer_id"]),
                        )
                        print(f"Created hardware item #{item_id}: {item_name} (Qty: {qty})")

            cur.execute("SELECT Organizer_id FROM `Organizer` ORDER BY Organizer_id ASC")
            orgs = [row["Organizer_id"] for row in cur.fetchall()]

            cur.execute("SELECT COUNT(*) AS cnt FROM `Venue_Area`")
            if cur.fetchone()["cnt"] == 0:
                for venue_name in SAMPLE_VENUES:
                    cur.execute("INSERT INTO `Venue_Area` (name) VALUES (%s)", (venue_name,))
                    print(f"Created venue: {venue_name}")

            cur.execute("SELECT COUNT(*) AS cnt FROM `Sponsor`")
            if cur.fetchone()["cnt"] == 0 and orgs:
                for idx, (sponsor_name, amount) in enumerate(SAMPLE_SPONSORS):
                    owner_id = orgs[idx % len(orgs)]
                    cur.execute(
                        "INSERT INTO `Sponsor` (name, organizer_id) VALUES (%s, %s)",
                        (sponsor_name, owner_id),
                    )
                    sponsor_id = cur.lastrowid
                    cur.execute(
                        "INSERT INTO `Contribution` (amount, sponsor_id) VALUES (%s, %s)",
                        (amount, sponsor_id),
                    )
                    print(f"Created sponsor: {sponsor_name} (${amount:.2f})")

            cur.execute("SELECT COUNT(*) AS cnt FROM `Session`")
            if cur.fetchone()["cnt"] == 0 and orgs:
                cur.execute("SELECT venue_id FROM `Venue_Area` WHERE name = %s", ("Main Hall A",))
                venue = cur.fetchone()
                cur.execute("SELECT sponsor_id FROM `Sponsor` WHERE name = %s", ("TechNova Labs",))
                sponsor = cur.fetchone()
                cur.execute(
                    "INSERT INTO `Session` (title, start_at, venue_id, sponsor_id, organizer_id) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (
                        "Opening Keynote",
                        "2026-12-20 09:30:00",
                        venue["venue_id"] if venue else None,
                        sponsor["sponsor_id"] if sponsor else None,
                        orgs[0],
                    ),
                )
                print("Created event: Opening Keynote")
                cur.execute(
                    "INSERT INTO `Session` (title, start_at, venue_id, sponsor_id, organizer_id) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    ("API Workshop", None, None, None, orgs[-1]),
                )
                print("Created event: API Workshop (TBA)")
        conn.commit()
        print("Seeding complete.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
