from db import get_connection
from pwdlib import PasswordHash

connection = get_connection()
password_hash = PasswordHash.recommended()

connection.executemany("""
    INSERT OR IGNORE INTO employees
    (name, email, password_hash, role, pto_minutes)
    VALUES (?, ?, ?, ?, ?)
    """, [
    ("Alex Morgan", "alex@shiftos.test",
     password_hash.hash("Employee123!"), "employee", 480),

    ("Sarah Chen", "sarah@shiftos.test",
     password_hash.hash("Manager123!"), "manager", 960)
])

if connection.execute("SELECT COUNT(*) FROM shifts").fetchone() [0] == 0:
    connection.executemany("""
    INSERT INTO shifts (employee_id, start_time, end_time)
    VALUES (?, ?, ?)
""", [
    (1, "2026-12-22 04:00", "2026-12-22 09:00"),
    (None, "2026-12-22 10:00", "2026-12-22 15:00"),
    (None, "2026-12-23 04:00", "2026-12-23 09:00")
])
connection.commit()
connection.close()