import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_tmp = tempfile.mkdtemp(prefix="hc_test_")
os.environ["DB_PATH"] = os.path.join(_tmp, "test.db")
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["WEB_SEARCH_ENABLED"] = "0"
os.environ["SECRET_KEY"] = "test-secret"
os.environ.setdefault("GROQ_API_KEY", "test-key")
