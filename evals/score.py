"""Usage: uv run python evals/score.py data/answer_key.csv data/taskade_flags.csv"""

import sys

from payoutguard.evals import main

if __name__ == "__main__":
    sys.exit(main())
