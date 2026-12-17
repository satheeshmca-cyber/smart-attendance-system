import csv
import sqlite3
from datetime import datetime

DB_NAME = "attendance.db"
DEFAULT_CUTOFF_TIME = "09:15:00"  # After this time -> marked as 'Late'


def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            student_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            department TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Present',
            FOREIGN KEY (student_id) REFERENCES students(student_id),
            UNIQUE(student_id, date)
        )
    """)

    conn.commit()
    conn.close()


def add_student(student_id: str, name: str, department: str) -> tuple[bool, str]:
    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cursor.execute(
            "INSERT INTO students (student_id, name, department, created_at) VALUES (?, ?, ?, ?)",
            (student_id.strip(), name.strip(), department.strip(), now),
        )
        conn.commit()
        conn.close()
        return True, f"Student {name.strip()} ({student_id.strip()}) registered successfully!"
    except sqlite3.IntegrityError:
        return False, f"Student ID '{student_id.strip()}' already exists."


def delete_student(student_id: str) -> tuple[bool, str]:
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM attendance WHERE student_id = ?", (student_id,))
    cursor.execute("DELETE FROM students WHERE student_id = ?", (student_id,))
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    if deleted > 0:
        return True, f"Removed student {student_id} and their attendance history."
    return False, f"Student {student_id} not found."


def get_student(student_id: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT student_id, name, department FROM students WHERE student_id = ?",
        (student_id.strip(),),
    )
    row = cursor.fetchone()
    conn.close()
    return row


def get_all_students():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT student_id, name, department, created_at FROM students ORDER BY name ASC")
    rows = cursor.fetchall()
    conn.close()
    return rows


def mark_attendance(student_id: str, cutoff_time: str = DEFAULT_CUTOFF_TIME) -> tuple[bool, str]:
    student = get_student(student_id)
    if not student:
        return False, f"Unknown QR / Student ID: {student_id}"

    today = datetime.now().strftime("%Y-%m-%d")
    current_time = datetime.now().strftime("%H:%M:%S")

    try:
        cutoff_clean = cutoff_time.strip()
        if len(cutoff_clean) == 5:  # e.g., "09:15" -> "09:15:00"
            cutoff_clean += ":00"
        status = "Late" if current_time > cutoff_clean else "Present"
    except ValueError:
        status = "Present"

    try:
        conn = sqlite3.connect(DB_NAME)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO attendance (student_id, date, time, status) VALUES (?, ?, ?, ?)",
            (student_id.strip(), today, current_time, status),
        )
        conn.commit()
        conn.close()
        return True, f"Marked {status.upper()}: {student[1]} ({student[0]}) at {current_time}"
    except sqlite3.IntegrityError:
        return False, f"Already marked today: {student[1]} ({student[0]})"


def delete_attendance_record(record_id: int) -> bool:
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM attendance WHERE id = ?", (record_id,))
    deleted = cursor.rowcount
    conn.commit()
    conn.close()
    return deleted > 0


def get_attendance(date_filter: str = "", status_filter: str = "All"):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    query = """
        SELECT a.id, a.date, a.time, a.student_id, s.name, s.department, a.status
        FROM attendance a
        JOIN students s ON a.student_id = s.student_id
        WHERE 1=1
    """
    params = []

    if date_filter.strip():
        query += " AND a.date = ?"
        params.append(date_filter.strip())

    if status_filter and status_filter != "All":
        query += " AND a.status = ?"
        params.append(status_filter)

    query += " ORDER BY a.date DESC, a.time DESC"

    cursor.execute(query, params)
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_daily_stats(target_date: str):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM students")
    total_students = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM attendance WHERE date = ? AND status = 'Present'",
        (target_date,),
    )
    present_count = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM attendance WHERE date = ? AND status = 'Late'",
        (target_date,),
    )
    late_count = cursor.fetchone()[0]

    conn.close()

    attended = present_count + late_count
    rate = (attended / total_students * 100) if total_students > 0 else 0.0

    return {
        "total_students": total_students,
        "present": present_count,
        "late": late_count,
        "absent": max(total_students - attended, 0),
        "rate": rate,
    }


def export_attendance_csv(filename: str, date_filter: str = "", status_filter: str = "All") -> int:
    rows = get_attendance(date_filter, status_filter)
    with open(filename, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Record ID", "Date", "Time", "Student ID", "Name", "Department", "Status"])
        writer.writerows(rows)
    return len(rows)