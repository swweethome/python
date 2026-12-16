import os


PORT = int(os.getenv("NOTIFICATION_PORT", "8002"))
DB_PATH = os.environ["NOTIFICATION_DB_PATH"]

SERVICE_API_KEY = os.environ["SERVICE_API_KEY"]

JWT_SECRET = os.environ["JWT_SECRET"]
JWT_ALGORITHM = "HS256"

TASK_URL = os.getenv(
    "TASK_URL",
    "http://task-service:8001"
)

HTTP_TIMEOUT = float(
    os.getenv("HTTP_TIMEOUT", "5")
)