import sqlite3
from pwdlib import PasswordHash

connection = sqlite3.connect("shiftos.db")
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

connection.commit()
connection.close()