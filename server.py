import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

APP_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("EMPLOYEE_DB_PATH", APP_DIR / "employee_db.sqlite3"))

mcp = FastMCP("sqlite-employee-database")

EMPLOYEE_COLUMNS = {
    "first_name", "last_name", "email", "phone", "gender", "date_of_birth",
    "hire_date", "department_id", "job_title", "employment_type",
    "employment_status", "salary_inr", "manager_id", "city", "state", "country"
}
SEARCHABLE_COLUMNS = {
    "first_name", "last_name", "email", "job_title", "employment_type",
    "employment_status", "city", "state", "country"
}

def connect() -> sqlite3.Connection:
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found at {DB_PATH}. Set EMPLOYEE_DB_PATH or place "
            "employee_db.sqlite3 beside server.py."
        )
    conn = sqlite3.connect(str(DB_PATH), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 15000")
    return conn

def rows_as_json(rows) -> str:
    return json.dumps([dict(row) for row in rows], ensure_ascii=False, default=str)

@mcp.tool()
def search_employees(
    search_term: str = "",
    department_id: int | None = None,
    city: str | None = None,
    employment_status: str | None = None,
    limit: int = 25
) -> str:
    """Search employees by name, email, job title, department, city, or status."""
    limit = max(1, min(int(limit), 200))
    clauses, params = [], []
    if search_term.strip():
        pattern = f"%{search_term.strip()}%"
        clauses.append("(first_name LIKE ? OR last_name LIKE ? OR email LIKE ? OR job_title LIKE ?)")
        params.extend([pattern] * 4)
    if department_id is not None:
        clauses.append("department_id = ?")
        params.append(int(department_id))
    if city:
        clauses.append("city LIKE ?")
        params.append(f"%{city}%")
    if employment_status:
        clauses.append("employment_status = ?")
        params.append(employment_status)
    sql = """
        SELECT e.*, d.department_name
        FROM employees e
        LEFT JOIN departments d ON d.department_id = e.department_id
    """
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY e.employee_id LIMIT ?"
    params.append(limit)
    with connect() as conn:
        return rows_as_json(conn.execute(sql, params).fetchall())

@mcp.tool()
def get_employee(employee_id: int) -> str:
    """Get one employee's full record by employee ID."""
    with connect() as conn:
        row = conn.execute("""
            SELECT e.*, d.department_name,
                   m.first_name || ' ' || m.last_name AS manager_name
            FROM employees e
            LEFT JOIN departments d ON d.department_id = e.department_id
            LEFT JOIN employees m ON m.employee_id = e.manager_id
            WHERE e.employee_id = ?
        """, (int(employee_id),)).fetchone()
        return json.dumps(dict(row) if row else {"error": "Employee not found"}, ensure_ascii=False)

@mcp.tool()
def list_departments() -> str:
    """List all departments and their divisions."""
    with connect() as conn:
        return rows_as_json(conn.execute(
            "SELECT department_id, department_name, division FROM departments ORDER BY department_name"
        ).fetchall())

@mcp.tool()
def create_employee(
    first_name: str,
    last_name: str,
    email: str,
    hire_date: str,
    department_id: int,
    job_title: str,
    employment_type: str,
    employment_status: str,
    salary_inr: int,
    phone: str | None = None,
    gender: str | None = None,
    date_of_birth: str | None = None,
    manager_id: int | None = None,
    city: str | None = None,
    state: str | None = None,
    country: str = "India"
) -> str:
    """Create an employee. Required dates should use YYYY-MM-DD format."""
    data = locals()
    columns = list(data.keys())
    values = [data[c] for c in columns]
    placeholders = ", ".join("?" for _ in columns)
    sql = f"INSERT INTO employees ({', '.join(columns)}) VALUES ({placeholders})"
    try:
        with connect() as conn:
            cur = conn.execute(sql, values)
            new_id = cur.lastrowid
            row = conn.execute("SELECT * FROM employees WHERE employee_id = ?", (new_id,)).fetchone()
            return json.dumps({"message": "Employee created", "employee": dict(row)}, ensure_ascii=False)
    except sqlite3.IntegrityError as exc:
        return json.dumps({"error": str(exc)})

@mcp.tool()
def update_employee(employee_id: int, updates: dict[str, Any]) -> str:
    """Update an employee. Only supplied fields are changed; employee_id cannot be changed."""
    if not updates:
        return json.dumps({"error": "No update fields supplied"})
    invalid = set(updates) - EMPLOYEE_COLUMNS
    if invalid:
        return json.dumps({"error": f"Unsupported fields: {sorted(invalid)}"})
    assignments = ", ".join(f"{column} = ?" for column in updates)
    values = list(updates.values()) + [int(employee_id)]
    try:
        with connect() as conn:
            cur = conn.execute(
                f"UPDATE employees SET {assignments} WHERE employee_id = ?", values
            )
            if cur.rowcount == 0:
                return json.dumps({"error": "Employee not found"})
            row = conn.execute("SELECT * FROM employees WHERE employee_id = ?", (int(employee_id),)).fetchone()
            return json.dumps({"message": "Employee updated", "employee": dict(row)}, ensure_ascii=False)
    except sqlite3.IntegrityError as exc:
        return json.dumps({"error": str(exc)})

@mcp.tool()
def delete_employee(employee_id: int, confirm: bool = False) -> str:
    """Delete an employee by ID. Set confirm=true only after the user explicitly approves deletion."""
    if not confirm:
        return json.dumps({
            "confirmation_required": True,
            "message": f"Confirm deletion of employee ID {employee_id} before proceeding."
        })
    with connect() as conn:
        cur = conn.execute("DELETE FROM employees WHERE employee_id = ?", (int(employee_id),))
        if cur.rowcount == 0:
            return json.dumps({"error": "Employee not found"})
        return json.dumps({"message": f"Employee {employee_id} deleted"})

@mcp.tool()
def get_employee_stats() -> str:
    """Return employee totals, salary averages, status counts, and department headcounts."""
    with connect() as conn:
        total = conn.execute("SELECT COUNT(*) AS n FROM employees").fetchone()["n"]
        avg_salary = conn.execute("SELECT AVG(salary_inr) AS n FROM employees").fetchone()["n"]
        statuses = conn.execute("""
            SELECT employment_status, COUNT(*) AS employee_count
            FROM employees GROUP BY employment_status ORDER BY employment_status
        """).fetchall()
        departments = conn.execute("""
            SELECT d.department_name, COUNT(e.employee_id) AS employee_count
            FROM departments d LEFT JOIN employees e ON e.department_id = d.department_id
            GROUP BY d.department_id, d.department_name ORDER BY d.department_name
        """).fetchall()
        return json.dumps({
            "total_employees": total,
            "average_salary_inr": round(avg_salary or 0, 2),
            "by_status": [dict(r) for r in statuses],
            "by_department": [dict(r) for r in departments]
        }, ensure_ascii=False)

@mcp.tool()
def query_employees(sql: str, limit: int = 200) -> str:
    """Run a read-only SELECT query against the database. Use tables employees and departments."""
    statement = sql.strip()
    if not re.match(r"^(SELECT|WITH)\b", statement, flags=re.IGNORECASE):
        return json.dumps({"error": "Only SELECT or WITH queries are allowed"})
    if ";" in statement or re.search(
        r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|ATTACH|DETACH|PRAGMA|VACUUM)\b",
        statement, flags=re.IGNORECASE
    ):
        return json.dumps({"error": "Only a single read-only query is allowed"})
    limit = max(1, min(int(limit), 500))
    try:
        # Open in SQLite read-only mode for this tool.
        uri = f"file:{DB_PATH.as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            cur = conn.execute(statement)
            result = cur.fetchmany(limit)
            return rows_as_json(result)
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return json.dumps({"error": str(exc)})

if __name__ == "__main__":
    mcp.run(transport="stdio")
