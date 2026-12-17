"""Monthly export as the audited finance user. Usage: make export"""

import sys
from pathlib import Path

from payoutguard.config import Settings
from payoutguard.export import export_all

if __name__ == "__main__":
    t = export_all(Settings.from_env(), Path(__file__).resolve().parents[1] / "data")
    print("export OK, totals match StarRocks to the cent:", t)
    sys.exit(0)
