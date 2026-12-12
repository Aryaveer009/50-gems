import sys
from pathlib import Path

# Lets the tests find the code in src/ with nothing installed.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
