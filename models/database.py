import sqlite3
from datetime import date

import config


def init_db():
    """Initialize the database by executing schema.sql."""
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    with open(config.SCHEMA_PATH, "r") as f:
        conn.executescript(f.read())
    conn.close()


def get_connection():
    """Return a connection with Row factory and foreign keys enabled."""
    conn = sqlite3.connect(config.DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


# --- Staff CRUD ---

def add_staff(name, department, voiceprint_path=None):
    """Insert a staff record. Returns the new staff id."""
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO staff (name, department, voiceprint_path) VALUES (?, ?, ?)",
            (name, department, voiceprint_path),
        )
        return cursor.lastrowid


def get_staff(staff_id):
    """Fetch a single staff record by id."""
    conn = get_connection()
    row = conn.execute("SELECT * FROM staff WHERE id = ?", (staff_id,)).fetchone()
    conn.close()
    return row


def get_all_staff():
    """Return all staff records."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM staff ORDER BY name").fetchall()
    conn.close()
    return rows


def update_staff_voiceprint(staff_id, voiceprint_path):
    """Update the voiceprint path for a staff member."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE staff SET voiceprint_path = ? WHERE id = ?",
            (voiceprint_path, staff_id),
        )


def delete_staff(staff_id):
    """Delete a staff record (cascades to attendance). Returns True if deleted."""
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM staff WHERE id = ?", (staff_id,))
        return cursor.rowcount > 0


# --- Attendance ---

def log_attendance(staff_id, timestamp, transcript, confidence):
    """Log an attendance entry. Returns the id, or None if already checked in today."""
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO attendance (staff_id, timestamp, transcript, confidence) "
                "VALUES (?, ?, ?, ?)",
                (staff_id, timestamp, transcript, confidence),
            )
            return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None


def get_attendance_by_date(date_str):
    """Return attendance records for a given date, joined with staff info."""
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT a.id, a.staff_id, s.name, s.department,
               a.timestamp, a.transcript, a.confidence
        FROM attendance a
        JOIN staff s ON a.staff_id = s.id
        WHERE date(a.timestamp) = ?
        ORDER BY a.timestamp
        """,
        (date_str,),
    ).fetchall()
    conn.close()
    return rows


def get_attendance_report(from_date, to_date):
    """Return an attendance summary for each staff member over a date range."""
    conn = get_connection()

    # Count total working days in range
    all_staff = conn.execute("SELECT id, name, department FROM staff ORDER BY name").fetchall()

    results = []
    for staff in all_staff:
        days_present = conn.execute(
            """
            SELECT COUNT(DISTINCT date(timestamp)) as cnt
            FROM attendance
            WHERE staff_id = ? AND date(timestamp) BETWEEN ? AND ?
            """,
            (staff["id"], from_date, to_date),
        ).fetchone()["cnt"]

        # Get list of dates attended
        attended_dates = conn.execute(
            """
            SELECT DISTINCT date(timestamp) as d
            FROM attendance
            WHERE staff_id = ? AND date(timestamp) BETWEEN ? AND ?
            ORDER BY d
            """,
            (staff["id"], from_date, to_date),
        ).fetchall()

        results.append({
            "staff_id": staff["id"],
            "name": staff["name"],
            "department": staff["department"],
            "days_present": days_present,
            "dates_attended": [r["d"] for r in attended_dates],
        })

    conn.close()
    return results


# --- Sessions ---

def create_session(date_str, started_at):
    """Create a new attendance session. Returns the session id."""
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO sessions (date, started_at) VALUES (?, ?)",
            (date_str, started_at),
        )
        return cursor.lastrowid


def end_session(session_id, ended_at):
    """Mark a session as ended."""
    with get_connection() as conn:
        conn.execute(
            "UPDATE sessions SET ended_at = ? WHERE id = ?",
            (ended_at, session_id),
        )
