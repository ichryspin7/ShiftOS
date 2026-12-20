import sqlite3

connection = sqlite3.connect("shiftos.db")
connection.execute("PRAGMA foreign_keys = ON")
cursor = connection.cursor()

cursor.execute("""
    CREATE TABLE IF NOT EXISTS employees (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('employee', 'manager')),
        pto_minutes INTEGER NOT NULL DEFAULT 0 CHECK(pto_minutes >= 0)
    
        )
    """)
cursor.execute("""
    CREATE TABLE IF NOT EXISTS shifts (
        id INTEGER PRIMARY KEY,
        employee_id INTEGER REFERENCES employees(id),
        start_time TEXT NOT NULL,
        end_time TEXT NOT NULL,
        CHECK(end_time > start_time)
      )
     """)
connection.commit()
connection.close()