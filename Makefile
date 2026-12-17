.PHONY: install check test lint export roster
install:
	uv sync
lint:
	uv run ruff check . && uv run ruff format --check .
test:
	uv run pytest --cov=payoutguard --cov-report=term-missing
check: lint test
export:
	set -a; [ -f .env ] && . ./.env; set +a; uv run python export/export_statements.py
roster:
	set -a; [ -f .env ] && . ./.env; set +a; uv run python export/export_roster.py
