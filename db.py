import os
import pymysql
from dotenv import load_dotenv

load_dotenv()


def get_db():
    return pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "hackathon_db"),
        cursorclass=pymysql.cursors.DictCursor,
    )


if __name__ == "__main__":
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("SHOW TABLES")
        tables = cur.fetchall()
    conn.close()
    print(f"Connected successfully! Found {len(tables)} tables.")
