import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = BASE_DIR / "artifacts"

APP_TITLE = "PhishGuard — URL Oltalama Tespit API"
APP_VERSION = "1.0.0"

SERVER_NODE = os.getenv("SERVER_NODE", "cloudevolution-home-server")
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27018/phishing_db")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "phishing_db")
MONGO_COLLECTION_NAME = os.getenv("MONGO_COLLECTION_NAME", "url_scans")