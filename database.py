import os
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

DB_PATH = os.getenv("DATABASE_PATH", str(Path(__file__).with_name("edusync.db")))

class DatabaseError(Exception):
    pass

def get_db():
    if "db" not in __import__("flask").g:
        from flask import g
        g.db = sqlite3.connect(DB_PATH, timeout=15)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 15000")
    return __import__("flask").g.db

def close_db(_error=None):
    from flask import g
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
    PRAGMA foreign_keys = ON;
    CREATE TABLE IF NOT EXISTS users (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      full_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
      password_hash TEXT NOT NULL,
      role TEXT NOT NULL CHECK(role IN ('student','advisor','admin')),
      department_id TEXT NOT NULL DEFAULT 'computing',
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS availability_slots (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      advisor_id INTEGER NOT NULL REFERENCES users(id),
      start_time TEXT NOT NULL, end_time TEXT NOT NULL,
      is_booked INTEGER NOT NULL DEFAULT 0,
      version INTEGER NOT NULL DEFAULT 1,
      UNIQUE(advisor_id, start_time)
    );
    CREATE TABLE IF NOT EXISTS appointments (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      student_id INTEGER NOT NULL REFERENCES users(id),
      advisor_id INTEGER NOT NULL REFERENCES users(id),
      slot_id INTEGER NOT NULL UNIQUE REFERENCES availability_slots(id),
      topic TEXT NOT NULL, notes TEXT DEFAULT '',
      status TEXT NOT NULL DEFAULT 'booked',
      start_time TEXT NOT NULL, end_time TEXT NOT NULL,
      created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE INDEX IF NOT EXISTS idx_slots_advisor_time ON availability_slots(advisor_id,start_time);
    CREATE INDEX IF NOT EXISTS idx_appointments_student ON appointments(student_id,start_time);
    """)
    conn.commit()
    conn.close()

def seed_demo_data():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    demo = [
      ("Student Demo", "student@edusync.local", "Student123!", "student"),
      ("Advisor Demo", "advisor@edusync.local", "Advisor123!", "advisor"),
      ("Administrator", "admin@edusync.local", "Admin123!", "admin"),
      ("Student Two", "student2@edusync.local", "Student123!", "student"),
    ]
    for name, email, password, role in demo:
        conn.execute("INSERT OR IGNORE INTO users(full_name,email,password_hash,role) VALUES(?,?,?,?)",
                     (name,email,generate_password_hash(password),role))
    advisor = conn.execute("SELECT id FROM users WHERE email='advisor@edusync.local'").fetchone()["id"]
    existing = conn.execute("SELECT COUNT(*) FROM availability_slots").fetchone()[0]
    if not existing:
        base = datetime.now().replace(second=0, microsecond=0) + timedelta(days=1)
        base = base.replace(hour=9, minute=0)
        for day in range(5):
            for hour in (9, 10, 11, 13, 14, 15):
                start = base + timedelta(days=day, hours=hour-9)
                end = start + timedelta(minutes=30)
                conn.execute("INSERT INTO availability_slots(advisor_id,start_time,end_time) VALUES(?,?,?)",
                             (advisor,start.isoformat(timespec="minutes"),end.isoformat(timespec="minutes")))
    conn.commit()
    conn.close()

def book_slot(slot_id, student_id, topic):
    if len(topic) > 250:
        raise DatabaseError("Topic must be 250 characters or fewer.")
    conn = sqlite3.connect(DB_PATH, timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout = 15000")
        conn.execute("BEGIN IMMEDIATE")
        slot = conn.execute("SELECT * FROM availability_slots WHERE id=?", (slot_id,)).fetchone()
        if not slot:
            raise DatabaseError("That availability slot does not exist.")
        if slot["is_booked"]:
            raise DatabaseError("Sorry, this slot was just booked. Please choose another time.")
        if slot["start_time"] <= datetime.now().isoformat(timespec="minutes"):
            raise DatabaseError("You can only book a future appointment.")
        changed = conn.execute("""UPDATE availability_slots SET is_booked=1, version=version+1
            WHERE id=? AND is_booked=0 AND version=?""", (slot_id,slot["version"])).rowcount
        if changed != 1:
            raise DatabaseError("This slot is no longer available. Please choose another time.")
        conn.execute("""INSERT INTO appointments(student_id,advisor_id,slot_id,topic,start_time,end_time)
            VALUES(?,?,?,?,?,?)""",
            (student_id,slot["advisor_id"],slot_id,topic,slot["start_time"],slot["end_time"]))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
