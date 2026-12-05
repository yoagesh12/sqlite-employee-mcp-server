# SQLite Employee MCP Server

A local MCP server that lets an AI assistant search, read, create, update, and delete employee records in SQLite.

## Included database

The included `employee_db.sqlite3` contains **10,000 employee records** and **12 departments**.

## Requirements

- Python 3.10+
- An MCP-compatible client (for example, Claude Desktop or another MCP host)

## Setup

### 1. Create and activate a virtual environment

Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Run the server

```bash
python server.py
```

The server uses standard input/output (stdio), which is the normal local MCP transport.
Keep the database beside `server.py`, or set `EMPLOYEE_DB_PATH` to its full path.

## MCP tools

| Tool | Description |
|---|---|
| `search_employees` | Search by name/email/job title, department ID, city, or employment status |
| `get_employee` | Get a full employee record by ID |
| `list_departments` | List departments and divisions |
| `create_employee` | Insert an employee |
| `update_employee` | Update selected fields for an employee |
| `delete_employee` | Delete by ID; requires `confirm=true` |
| `get_employee_stats` | Totals, average salary, status counts, and department headcounts |
| `query_employees` | Execute a read-only SQL `SELECT` / `WITH` query |

## Claude Desktop configuration example

Use the absolute path to `server.py` and your Python executable. Example for Windows:

```json
{
  "mcpServers": {
    "employee-sqlite": {
      "command": "C:\\path\\to\\sqlite_employee_mcp\\.venv\\Scripts\\python.exe",
      "args": [
        "C:\\path\\to\\sqlite_employee_mcp\\server.py"
      ],
      "env": {
        "EMPLOYEE_DB_PATH": "C:\\path\\to\\sqlite_employee_mcp\\employee_db.sqlite3"
      }
    }
  }
}
```

Restart the MCP client after saving its configuration.

## Example natural-language requests

- "Find employees named Karthik."
- "Show employees in the Engineering department."
- "Get employee ID 25."
- "List all departments."
- "Add a full-time employee named Ananya Rao..."
- "Change employee 25's salary to 900000."
- "Show employee count by department."
- "Delete employee 25." The assistant should ask for explicit approval before calling the delete tool with `confirm=true`.

## Safety notes

- SQL values in normal CRUD tools are parameterized.
- Updates are restricted to known employee columns.
- The custom SQL tool is read-only and permits one `SELECT` / `WITH` statement.
- Deletion requires an explicit confirmation flag. An MCP client should still obtain user approval before invoking it.
- This is a local development project. Add authentication, authorization, backups, audit logging, and network protections before exposing it to other users or production systems.
