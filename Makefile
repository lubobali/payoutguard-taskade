.PHONY: install check test lint
install:
	uv sync
lint:
	uv run ruff check . && uv run ruff format --check .
test:
	uv run pytest --cov=payoutguard --cov-report=term-missing
check: lint test
