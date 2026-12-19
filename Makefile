SHELL := /bin/bash
.PHONY: migrate seed api worker test test-security web web-build eval-retrieval eval-model smoke
migrate:
	alembic upgrade head
seed:
	python -m server.seed seed
api:
	uvicorn server.main:app --host 127.0.0.1 --port 8000 --no-access-log
worker:
	@python -m server.worker --kind sync & sync=$!; python -m server.worker --kind ask & ask=$!; trap 'kill "$sync" "$ask" 2>/dev/null || true' EXIT INT TERM; wait -n "$sync" "$ask"
test:
	python -m pytest -m 'not integration'
test-security:
	python -m pytest -m integration
web:
	cd web && npm run dev
web-build:
	cd web && npm run build
eval-retrieval:
	KW_SYNTHETIC_EVAL=1 python -m eval.run --split holdout
eval-model:
	KW_SYNTHETIC_EVAL=1 python -m eval.run --split holdout --generation
smoke:
	python -m server.model_smoke
