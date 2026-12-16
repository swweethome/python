import os

PORT = int(os.getenv("TASK_PORT", "8001"))

DB_PATH = os.environ["TASK_DB_PATH"]

NOTIFICATION_URL = os.environ["NOTIFICATION_URL"]
AUDIT_URL = os.environ["AUDIT_URL"]

HTTP_TIMEOUT = float(os.getenv("HTTP_TIMEOUT", "5"))

JWT_SECRET = os.environ["JWT_SECRET"]
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 480

SERVICE_API_KEY = os.environ["SERVICE_API_KEY"]

ADMIN_LOGIN = os.getenv("ADMIN_LOGIN", "admin")
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]

DEADLINE_SCAN_SECONDS = int(
    os.getenv("DEADLINE_SCAN_SECONDS", "300")
)