"""Portal settings, read from the project's .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]          # D:\VAAHINI
load_dotenv(ROOT / ".env")

JWT_SECRET = os.getenv("PORTAL_JWT_SECRET", "")
JWT_ALGORITHM = "HS256"
TOKEN_HOURS = int(os.getenv("PORTAL_TOKEN_HOURS", "8"))
DB_URL = f"sqlite:///{ROOT / 'portal' / 'backend' / 'portal.db'}"
CORS_ORIGINS = ["http://localhost:5173"]            # React dev server (phase 3)

if not JWT_SECRET:
    raise RuntimeError("PORTAL_JWT_SECRET is missing in .env")