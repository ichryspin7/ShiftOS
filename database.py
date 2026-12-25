from db import get_connection

connection = get_connection()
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
cursor.execute("""
    CREATE TABLE IF NOT EXISTS pto_requests (
        id INTEGER PRIMARY KEY,
        employee_id INTEGER NOT NULL REFERENCES employees(id),
        request_date TEXT NOT NULL,
        minutes INTEGER NOT NULL CHECK(minutes > 0),
        status TEXT NOT NULL DEFAULT 'pending'
            CHECK(status IN ('pending', 'approved', 'rejected')),
        reviewed_by INTEGER REFERENCES employees(id)
        
    )
""")
connection.commit()
connection.close()