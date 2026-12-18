import sqlite3
from pathlib import Path
from contextlib import contextmanager


class DirectoryRepository:
    def __init__(self, db_path):
        self.db_path = db_path
        Path(db_path).parent.mkdir(
            parents=True, exist_ok=True
        )
        self.init_db()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")

        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self):
        with self.connect() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS departments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    code TEXT NOT NULL UNIQUE,
                    manager_id INTEGER,
                    FOREIGN KEY (manager_id)
                        REFERENCES employees(id)
                );

                CREATE TABLE IF NOT EXISTS employees (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    login TEXT NOT NULL UNIQUE,
                    full_name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    department_id INTEGER NOT NULL,
                    role TEXT NOT NULL DEFAULT 'employee'
                        CHECK (role IN (
                            'admin', 'manager', 'employee'
                        )),
                    is_active INTEGER NOT NULL DEFAULT 1
                        CHECK (is_active IN (0, 1)),
                    FOREIGN KEY (department_id)
                        REFERENCES departments(id)
                );
            """)

    def add_department(self, name, code):
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO departments (name, code)
                VALUES (?, ?)
                """,
                (name, code)
            )

            row = conn.execute(
                "SELECT * FROM departments WHERE id = ?",
                (cursor.lastrowid,)
            ).fetchone()

            return dict(row)

    def get_departments(self):
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM departments ORDER BY id"
            ).fetchall()

            return [dict(row) for row in rows]

    def get_department(self, department_id):
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM departments WHERE id = ?",
                (department_id,)
            ).fetchone()

            return dict(row) if row else None

    def get_department_by_code(self, code):
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM departments WHERE code = ?",
                (code,)
            ).fetchone()

            return dict(row) if row else None

    def add_employee(
        self, login, full_name, password_hash,
        department_id, role="employee"
    ):
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO employees (
                    login, full_name, password_hash,
                    department_id, role
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    login, full_name, password_hash,
                    department_id, role
                )
            )

            row = conn.execute(
                """
                SELECT id, login, full_name,
                       department_id, role, is_active
                FROM employees WHERE id = ?
                """,
                (cursor.lastrowid,)
            ).fetchone()

            return dict(row)

    def get_employee(self, employee_id):
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT id, login, full_name,
                       department_id, role, is_active
                FROM employees WHERE id = ?
                """,
                (employee_id,)
            ).fetchone()

            return dict(row) if row else None

    def get_employee_by_login(self, login):
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM employees WHERE login = ?",
                (login,)
            ).fetchone()

            return dict(row) if row else None

    def get_employees(self, department_id=None):
        query = """
            SELECT id, login, full_name,
                   department_id, role, is_active
            FROM employees
        """
        params = []

        if department_id is not None:
            query += " WHERE department_id = ?"
            params.append(department_id)

        query += " ORDER BY id"

        with self.connect() as conn:
            rows = conn.execute(
                query, params
            ).fetchall()

            return [dict(row) for row in rows]

    def assign_manager(self, department_id, manager_id):
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE departments
                SET manager_id = ?
                WHERE id = ?
                """,
                (manager_id, department_id)
            )

        return self.get_department(department_id)

    def set_employee_state(self, employee_id, is_active):
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE employees
                SET is_active = ?
                WHERE id = ?
                """,
                (int(is_active), employee_id)
            )

        return self.get_employee(employee_id)