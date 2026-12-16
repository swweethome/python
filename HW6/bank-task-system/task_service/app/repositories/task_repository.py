import sqlite3
from pathlib import Path
from contextlib import contextmanager


class TaskRepository:
    FILTER_FIELDS = {
        "from_department",
        "to_department",
        "status",
        "priority",
        "assignee",
        "author_id"
    }

    UPDATE_FIELDS = {
        "title",
        "description",
        "to_department",
        "assignee",
        "priority",
        "status",
        "deadline",
        "updated_at"
    }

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
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT NOT NULL,
                    author_id INTEGER NOT NULL,
                    from_department INTEGER NOT NULL,
                    to_department INTEGER NOT NULL,
                    assignee INTEGER,
                    priority TEXT NOT NULL
                        CHECK (priority IN (
                            'low', 'medium', 'high', 'critical'
                        )),
                    status TEXT NOT NULL DEFAULT 'new'
                        CHECK (status IN (
                            'new', 'in_progress', 'on_review',
                            'done', 'rejected'
                        )),
                    deadline TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,

                    FOREIGN KEY (author_id)
                        REFERENCES employees(id),
                    FOREIGN KEY (from_department)
                        REFERENCES departments(id),
                    FOREIGN KEY (to_department)
                        REFERENCES departments(id),
                    FOREIGN KEY (assignee)
                        REFERENCES employees(id)
                );

                CREATE TABLE IF NOT EXISTS comments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task_id INTEGER NOT NULL,
                    author_id INTEGER NOT NULL,
                    text TEXT NOT NULL,
                    created_at TEXT NOT NULL,

                    FOREIGN KEY (task_id)
                        REFERENCES tasks(id),
                    FOREIGN KEY (author_id)
                        REFERENCES employees(id)
                );

                CREATE INDEX IF NOT EXISTS idx_tasks_status
                    ON tasks(status);

                CREATE INDEX IF NOT EXISTS idx_tasks_department
                    ON tasks(to_department);

                CREATE INDEX IF NOT EXISTS idx_comments_task
                    ON comments(task_id);
            """)

    def add(self, data):
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks (
                    title, description, author_id,
                    from_department, to_department,
                    assignee, priority, status,
                    deadline, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    data["title"],
                    data["description"],
                    data["author_id"],
                    data["from_department"],
                    data["to_department"],
                    data.get("assignee"),
                    data["priority"],
                    data["status"],
                    data.get("deadline"),
                    data["created_at"],
                    data["updated_at"]
                )
            )

            row = conn.execute(
                "SELECT * FROM tasks WHERE id = ?",
                (cursor.lastrowid,)
            ).fetchone()

            return dict(row)

    def get_by_id(self, task_id):
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM tasks WHERE id = ?",
                (task_id,)
            ).fetchone()

            return dict(row) if row else None

    def get_all(self, filters=None):
        query = "SELECT * FROM tasks WHERE 1 = 1"
        params = []

        for field, value in (filters or {}).items():
            if field not in self.FILTER_FIELDS:
                raise ValueError(
                    f"Недопустимый фильтр: {field}"
                )

            if value is not None:
                query += f" AND {field} = ?"
                params.append(value)

        query += " ORDER BY id DESC"

        with self.connect() as conn:
            rows = conn.execute(
                query, params
            ).fetchall()

            return [dict(row) for row in rows]

    def update(self, task_id, changes):
        if not changes:
            return self.get_by_id(task_id)

        for field in changes:
            if field not in self.UPDATE_FIELDS:
                raise ValueError(
                    f"Недопустимое поле: {field}"
                )

        assignments = ", ".join(
            f"{field} = ?" for field in changes
        )

        params = list(changes.values())
        params.append(task_id)

        with self.connect() as conn:
            cursor = conn.execute(
                f"""
                UPDATE tasks
                SET {assignments}
                WHERE id = ?
                """,
                params
            )

            if cursor.rowcount == 0:
                return None

            row = conn.execute(
                "SELECT * FROM tasks WHERE id = ?",
                (task_id,)
            ).fetchone()

            return dict(row)

    def add_comment(
        self, task_id, author_id, text, created_at
    ):
        with self.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO comments (
                    task_id, author_id, text, created_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (task_id, author_id, text, created_at)
            )

            row = conn.execute(
                "SELECT * FROM comments WHERE id = ?",
                (cursor.lastrowid,)
            ).fetchone()

            return dict(row)

    def get_comments(self, task_id):
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM comments
                WHERE task_id = ?
                ORDER BY id
                """,
                (task_id,)
            ).fetchall()

            return [dict(row) for row in rows]