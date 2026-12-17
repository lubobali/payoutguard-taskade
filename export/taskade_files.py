"""Build the Taskade upload files. Usage: make taskade"""

from pathlib import Path

from payoutguard.taskade_files import write_all

if __name__ == "__main__":
    for p in write_all(Path(__file__).resolve().parents[1] / "data", seed=20261217):
        print(f"{p.relative_to(p.parents[2])}  {p.stat().st_size:,} bytes")
