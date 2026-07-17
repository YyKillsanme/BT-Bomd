import sys
from pathlib import Path

# Ensure the repository root (which holds query_app.py) is importable when
# pytest is invoked from any working directory.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
