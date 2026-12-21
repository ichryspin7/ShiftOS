from fastapi import FastAPI, HTTPException
from db import get_connection
from contextlib import closing

app = FastAPI(title="ShiftOS")

@app.get("/")
def home():
    return {"message": "ShiftOS is operational"}
@app.get("/employees")
def get_employees():
    with closing(get_connection()) as connection:
        employees = connection.execute("""
            SELECT id, name, role FROM employees
        """).fetchall()

    return [dict(employee) for employee in employees]

@app.get("/shifts/available")
def get_available_shifts():
    with closing(get_connection()) as connection:
        shifts = connection.execute("""
            SELECT * FROM shifts
            WHERE employee_id IS NULL
        """).fetchall()

    return [dict(shift) for shift in shifts]

@app.get("/shifts/assigned/{employee_id}")
def get_assigned_shifts(employee_id: int):
    with closing(get_connection()) as connection:
        shifts = connection.execute("""
            SELECT * FROM shifts
            WHERE employee_id = ?
        """, (employee_id,)).fetchall()

    return [dict(shift) for shift in shifts]

@app.post("/shifts/{shift_id}/claim")
def claim_shift(shift_id: int, employee_id: int):
    with closing(get_connection()) as connection:
        with connection:
            connection.execute("BEGIN IMMEDIATE")
            employee = connection.execute("""
                SELECT id FROM employees
                WHERE id = ? AND role = 'employee'
                """, (employee_id,)).fetchone()

            if employee is None:
                raise HTTPException(403, "Ineligible employee")


            overlap = connection.execute("""
            SELECT 1 FROM shifts AS existing
            JOIN shifts AS target ON target.id = ?
            WHERE existing.employee_id = ?
            AND existing.start_time < target.end_time
            AND existing.end_time > target.start_time
            """, (shift_id, employee_id)).fetchone()

            if overlap:
                raise HTTPException(409, "Overlapping shift")
            result = connection.execute("""
                UPDATE shifts
                SET employee_id = ?
                WHERE id = ? AND employee_id IS NULL
            """, (employee_id, shift_id))
            if result.rowcount == 0:
                raise HTTPException(409, "Shift unavailable")

        return {"message": "Shift claimed success"}

