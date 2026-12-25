from fastapi import FastAPI, HTTPException
from db import get_connection
from contextlib import closing
import os
from starlette.middleware.sessions import SessionMiddleware
from fastapi import Request, Form
from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()

app = FastAPI(title="ShiftOS")
app.add_middleware(
    SessionMiddleware,
    secret_key=os.environ["SHIFTOS_SECRET_KEY"]
)
@app.get("/")
def home():
    return {"message": "ShiftOS is operational"}
@app.get("/employees")
def get_employees(request: Request):
    current_employee = get_current_employee(request)

    if current_employee["role"] != "manager":
        raise HTTPException(status_code=403, detail="Access denied")
    with closing(get_connection()) as connection:
        employees = connection.execute("""
            SELECT id, name, role FROM employees
        """).fetchall()

    return [dict(employee) for employee in employees]

@app.get("/shifts/available")
def get_available_shifts(request: Request):
    get_current_employee(request)
    with closing(get_connection()) as connection:
        shifts = connection.execute("""
            SELECT * FROM shifts
            WHERE employee_id IS NULL
        """).fetchall()

    return [dict(shift) for shift in shifts]

@app.get("/shifts/assigned/{employee_id}")
def get_assigned_shifts(employee_id: int, request: Request):
    current_employee = get_current_employee(request)

    if current_employee["id"] != employee_id and current_employee["role"] != "manager":
        raise HTTPException(status_code=403, detail="Access denied")
    with closing(get_connection()) as connection:
        shifts = connection.execute("""
            SELECT * FROM shifts
            WHERE employee_id = ?
        """, (employee_id,)).fetchall()

    return [dict(shift) for shift in shifts]

@app.post("/shifts/{shift_id}/claim")
def claim_shift(shift_id: int, request: Request):
    employee_id = get_current_employee(request)["id"]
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

@app.post("/login")
def login(request: Request, email: str = Form(), password: str = Form()):
    with closing(get_connection()) as connection:
        employee = connection.execute("""
            SELECT * FROM employees WHERE email = ?
        """, (email,)).fetchone()
    if employee is None or not password_hash.verify(
        password, employee["password_hash"]
    ):
        raise HTTPException(401, "Invalid credentials")

    request.session.clear()
    request.session["employee_id"] = employee["id"]
    return{"message": "Login successful"}

def get_current_employee(request: Request):
    employee_id = request.session.get("employee_id")

    if employee_id is None:
        raise HTTPException(401, "Not authenticated")

    with closing(get_connection()) as connection:
        employee = connection.execute("""
            SELECT id, name, role, pto_minutes
            FROM employees WHERE ID = ?
            """, (employee_id,)).fetchone()

        if employee is None:
            request.session.clear()
            raise HTTPException(401, "Invalid session")

        return dict(employee)

@app.get("/me")
def get_profile(request: Request):
    return get_current_employee(request)

@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return{"message": "Logout successful"}

