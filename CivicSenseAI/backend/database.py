"""
SQLite connection + schema. Zero external DB server needed - the whole
thing is one file on disk, created automatically on first run.
"""
import sqlite3
import os

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "database")
DB_PATH = os.path.join(DB_DIR, "complaints.db")

os.makedirs(DB_DIR, exist_ok=True)


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT NOT NULL,
            location TEXT,
            latitude REAL,
            longitude REAL,
            complaint TEXT NOT NULL,
            category TEXT,
            sentiment TEXT,
            sentiment_score REAL,
            priority TEXT,
            priority_score REAL,
            department TEXT,
            status TEXT DEFAULT 'Pending',
            image_path TEXT,
            remarks TEXT,
            duplicate_of TEXT,
            upvotes INTEGER DEFAULT 0,
            escalated INTEGER DEFAULT 0,
            sla_deadline TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS otp_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            target TEXT NOT NULL,
            otp_hash TEXT NOT NULL,
            purpose TEXT NOT NULL,
            verified INTEGER DEFAULT 0,
            verify_token TEXT,
            token_expires_at TEXT,
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS upvote_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id TEXT NOT NULL,
            device_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(complaint_id, device_id)
        )
    """)

    conn.commit()
    conn.close()
