import sys
from pathlib import Path

# Add backend/ directory to sys.path so `app.*` imports resolve cleanly on Vercel
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app, init_db  # noqa: E402

# Ensure tables are initialized even when serverless adapter omits ASGI lifespan
init_db()
