.PHONY: setup test audit typecheck build run lint clean

PY ?= python3
PIP ?= $(PY) -m pip

setup: ## Install backend + frontend deps
	$(PIP) install --break-system-packages -e ".[dev]"
	cd frontend && npm install

test: ## Run the full pytest suite
	$(PY) -m pytest tests/ -q

audit: ## Zero-API / zero-login policy gate
	$(PY) scripts/audit_zero_api.py

typecheck: ## Backend compile + frontend tsc
	$(PY) -m compileall -q tweetxfind
	cd frontend && npm run typecheck

build: ## Build the frontend SPA into frontend/dist
	cd frontend && npm run build

run: ## Start the production server (API + SPA on :8000)
	$(PY) -m tweetxfind.cli serve --host 0.0.0.0 --port 8000

dev: ## Start the API server (frontend dev server proxies /api)
	$(PY) -m tweetxfind.cli serve --host 0.0.0.0 --port 8000

lint: ## ruff check (if installed)
	$(PY) -m ruff check tweetxfind tests scripts || echo "ruff not installed — skipping"

clean: ## Remove build artifacts
	rm -rf frontend/dist frontend/node_modules .pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
