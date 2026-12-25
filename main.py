from fastapi import FastAPI, HTTPException
from db import get_connection
from contextlib import closing
import os
from starlette.middleware.sessions import SessionMiddleware
from fastapi import Request, Form
from pwdlib import PasswordHash
from datetime import date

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

@app.post("/pto/requests", status_code=201)
def submit_pto(request: Request, request_date: date = Form(),
               minutes: int = Form(gt=0)):
    employee = get_current_employee(request)

    with closing(get_connection()) as connection:
        with connection:
            result = connection.execute("""
                INSERT INTO pto_requests 
                (employee_id, request_date, minutes)
                VALUES (?, ?, ?)
            """, (employee["id"], request_date.isoformat(), minutes))

        return {"message": "PTO request submitted",
                "request_id": result.lastrowid}

@app.get("/pto/requests")
def get_pto_requests(request: Request):
        employee = get_current_employee(request)

        with closing(get_connection()) as connection:
            if employee["role"] == "manager":
                requests = connection.execute("""
                    SELECT * FROM pto_requests
                    """).fetchall()
            else:
                requests = connection.execute("""
                    SELECT * FROM pto_requests
                    WHERE employee_id = ?
                    """, (employee["id"],)).fetchall()

        return [dict(item) for item in requests]

@app.post("/pto/requests/{request_id}/approve")
def approve_pto(request_id: int, request: Request):
    manager = get_current_employee(request)

    if manager["role"] != "manager":
        raise HTTPException(403, "Access denied")

    with closing(get_connection()) as connection:
        with connection:
            connection.execute("BEGIN IMMEDIATE")

            pto = connection.execute("""
                SELECT * FROM pto_requests WHERE ID = ?
                """, (request_id,)).fetchone()

            if pto is None:
                raise HTTPException(404, "Request not found")

            if pto["status"] != "pending":
                raise HTTPException(409, "Request already reviewed")

            if pto ["employee_id"] == manager["id"]:
                raise HTTPException(403, "Cannot approve own request")

            result = connection.execute("""
                UPDATE employees
                SET pto_minutes = pto_minutes - ?
                WHERE id = ? AND pto_minutes >= ?
                """, (pto["minutes"], pto["employee_id"], pto["minutes"]))

            if result.rowcount == 0:
                raise HTTPException(409, "Insufficient PTO balance")

            connection.execute("""
                UPDATE pto_requests
                SET status = 'approved', reviewed_by = ?
                WHERE id = ?
                """, (manager["id"], request_id))

    return {"message": "PTO request approved"}

@app.post("/pto/requests/{request_id}/reject")
def reject_pto(request_id: int, request: Request):
    manager = get_current_employee(request)

    if manager["role"] != "manager":
        raise HTTPException(403, "Access denied")

    with closing(get_connection()) as connection:
        with connection:
            result = connection.execute("""
                UPDATE pto_requests
                SET status = 'rejected', reviewed_by = ?
                WHERE id = ? AND status = 'pending'
                AND employee_id != ?
                """, (manager["id"], request_id, manager["id"]))

            if result.rowcount == 0:
                raise HTTPException(409, "Request cannot be rejected")

    return {"message": "PTO request rejected"}