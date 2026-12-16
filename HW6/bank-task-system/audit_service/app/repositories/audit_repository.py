import json
import sqlite3

from pathlib import Path
from contextlib import contextmanager


class AuditRepository:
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
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL UNIQUE,
                    task_id INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    actor INTEGER,
                    old_value TEXT,
                    new_value TEXT,
                    timestamp TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_audit_task
                    ON audit_log(task_id);

                CREATE INDEX IF NOT EXISTS idx_audit_actor
                    ON audit_log(actor);

                CREATE TRIGGER IF NOT EXISTS prevent_audit_update
                BEFORE UPDATE ON audit_log
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'Audit records cannot be updated'
                    );
                END;

                CREATE TRIGGER IF NOT EXISTS prevent_audit_delete
                BEFORE DELETE ON audit_log
                BEGIN
                    SELECT RAISE(
                        ABORT,
                        'Audit records cannot be deleted'
                    );
                END;
            """)

    @staticmethod
    def deserialize(row):
        record = dict(row)

        for field in ("old_value", "new_value"):
            if record[field] is not None:
                record[field] = json.loads(record[field])

        return record

    def add(self, data):
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_log (
                    event_id,
                    task_id,
                    action,
                    actor,
                    old_value,
                    new_value,
                    timestamp
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO NOTHING
                """,
                (
                    data["event_id"],
                    data["task_id"],
                    data["action"],
                    data["actor"],
                    json.dumps(
                        data["old_value"],
                        ensure_ascii=False
                    ),
                    json.dumps(
                        data["new_value"],
                        ensure_ascii=False
                    ),
                    data["timestamp"]
                )
            )

            row = conn.execute(
                """
                SELECT * FROM audit_log
                WHERE event_id = ?
                """,
                (data["event_id"],)
            ).fetchone()

            return self.deserialize(row)

    def get_all(
        self,
        task_id=None,
        actor=None,
        action=None
    ):
        query = """
            SELECT * FROM audit_log
            WHERE 1 = 1
        """

        params = []

        if task_id is not None:
            query += " AND task_id = ?"
            params.append(task_id)

        if actor is not None:
            query += " AND actor = ?"
            params.append(actor)

        if action is not None:
            query += " AND action = ?"
            params.append(action)

        query += " ORDER BY id DESC"

        with self.connect() as conn:
            rows = conn.execute(
                query,
                params
            ).fetchall()

            return [
                self.deserialize(row)
                for row in rows
            ]