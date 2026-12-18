import sqlite3
from pathlib import Path
from contextlib import contextmanager


class NotificationRepository:
    def __init__(self, db_path):
        self.db_path = db_path

        Path(db_path).parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.init_db()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row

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
                CREATE TABLE IF NOT EXISTS notifications (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    event_type TEXT NOT NULL,
                    task_id INTEGER NOT NULL,
                    recipient INTEGER,
                    department INTEGER NOT NULL,
                    message TEXT NOT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0
                        CHECK (is_read IN (0, 1)),
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_notifications_department
                    ON notifications(department);

                CREATE INDEX IF NOT EXISTS idx_notifications_recipient
                    ON notifications(recipient);
            """)

    def add(self, data):
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO notifications (
                    event_id, event_type, task_id,
                    recipient, department,
                    message, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO NOTHING
                """,
                (
                    data["event_id"],
                    data["event_type"],
                    data["task_id"],
                    data["recipient"],
                    data["department"],
                    data["message"],
                    data["created_at"]
                )
            )

            row = conn.execute(
                """
                SELECT * FROM notifications
                WHERE event_id = ?
                """,
                (data["event_id"],)
            ).fetchone()

            return dict(row)

    def get_by_id(self, notification_id):
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM notifications
                WHERE id = ?
                """,
                (notification_id,)
            ).fetchone()

            return dict(row) if row else None

    def get_all(
        self,
        department=None,
        recipient=None,
        is_read=None
    ):
        query = """
            SELECT * FROM notifications
            WHERE 1 = 1
        """

        params = []

        if department is not None:
            query += " AND department = ?"
            params.append(department)

        if recipient is not None:
            query += " AND recipient = ?"
            params.append(recipient)

        if is_read is not None:
            query += " AND is_read = ?"
            params.append(int(is_read))

        query += " ORDER BY id DESC"

        with self.connect() as conn:
            rows = conn.execute(
                query,
                params
            ).fetchall()

            return [dict(row) for row in rows]

    def mark_as_read(self, notification_id):
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE notifications
                SET is_read = 1
                WHERE id = ?
                """,
                (notification_id,)
            )

        return self.get_by_id(notification_id)