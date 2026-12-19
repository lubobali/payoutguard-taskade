.PHONY: install check test lint export roster plant taskade webhook-probe close-run eval-run pull-eval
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
plant:
	uv run python export/plant_eval.py $(ARGS)
taskade:
	uv run python export/taskade_files.py
webhook-probe:
	set -a; [ -f .env ] && . ./.env; set +a; uv run python -m payoutguard.webhook probe
close-run:
	set -a; [ -f .env ] && . ./.env; set +a; uv run python -m payoutguard.webhook run --month $(MONTH)
eval-run:
	set -a; [ -f .env ] && . ./.env; set +a; uv run python -m payoutguard.webhook eval --set $(SET)
pull-eval:
	set -a; [ -f .env ] && . ./.env; set +a; uv run python -m payoutguard.taskade_api --set $(SET)
