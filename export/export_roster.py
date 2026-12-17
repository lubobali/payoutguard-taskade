"""One-time DBA export of agent contracts. Usage: make roster (needs admin user in env for this run only)"""

import os
from pathlib import Path

from payoutguard.config import Settings
from payoutguard.export import export_roster

if __name__ == "__main__":
    env = dict(os.environ)
    env["STARROCKS_USER"] = env.get("STARROCKS_ADMIN_USER", "root")
    env["STARROCKS_PASSWORD"] = env.get("STARROCKS_ADMIN_PASSWORD", "")
    n = export_roster(Settings.from_env(env), Path(__file__).resolve().parents[1] / "data")
    print(f"roster OK: {n} agent contracts")
