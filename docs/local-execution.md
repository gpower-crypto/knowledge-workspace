# Run Knowledge Workspace locally

The main demo uses real MiniLM embeddings, real Qwen3 4B GGUF inference, PostgreSQL 16/pgvector and the stateful synthetic source. It does not contact Google or a paid inference service. Public model and package downloads require network access. The verified runner was Ubuntu x86-64 with Python 3.12, Node 22 and two CPU threads; Docker Compose on a developer machine and the complete instructions below have not been separately rehearsed as a single clean-checkout script. The runner verified the actual model artifacts, database migrations, application, API and browser flows.

## 1. Prerequisites

Linux x86-64 or WSL2, Bash, Python 3.12 (with venv), Node 22/npm, Docker Engine + Compose v2, curl, tar, sha256sum and Make. Ensure ports 5432, 8000, 8080 and 5173 are unused. A practical starting point is 8 GB free RAM and 10 GB free disk; actual memory needs depend on your OS and concurrent processes. No model/API key needed. Commands are run from the repository root.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -e '.[test]' -c requirements-model-cpu.txt
npm ci --prefix web
```

The Python constraint file records the successful Linux CPU runner's exact resolved package versions (excluding the local editable package), not a cross-platform hash lock. npm uses the committed lockfile. Docker's pgvector image is a version tag, not an immutable digest. On a different CPU/OS, resolve compatible wheels deliberately and record changes; do not imply identical results without verification.

## 2. Generate local-only configuration

```bash
python - <<'PY'
import json, secrets
from pathlib import Path
p = Path(".env")
if p.exists():
    raise SystemExit(".env already exists; keep its values or edit explicitly")
m = json.loads(Path("models-manifest.json").read_text())
admin, app = secrets.token_hex(24), secrets.token_hex(24)
values = {
    "KW_DB_PASSWORD": admin,
    "KW_APP_DB_PASSWORD": app,
    "DATABASE_URL": f"postgresql+psycopg://kw_app:{app}@127.0.0.1:5432/kw",
    "KW_MIGRATION_DATABASE_URL": f"postgresql+psycopg://kw_admin:{admin}@127.0.0.1:5432/kw",
    "KW_PROFILE": "local",
    "KW_PROVIDER": "simulator",
    "KW_MODEL_URL": "http://127.0.0.1:8080",
    "KW_EMBED_MODEL_DIR": "./models/embedding",
    "KW_EMBED_REVISION": m["embedding"]["revision"],
    "KW_GENERATOR_SHA256": m["generation"]["sha256"],
    "KW_SESSION_SECRET": secrets.token_hex(32),
    "KW_LOCAL_PASSWORD": "local-demo-only-2026",
    "KW_ORIGIN": "http://127.0.0.1:5173",
}
p.write_text("".join(f"{k}={v}\n" for k, v in values.items()))
p.chmod(0o600)
PY
set -a; source .env; set +a
```

Do not commit .env. The supplied demo password is intentionally public and for synthetic local identities only; it is not a production credential. Existing Compose volumes retain their original DB passwords; do not regenerate .env against an existing volume without managing that change.

## 3. Download the exact verified model artifacts

```bash
python ops/prepare_models.py \
  --embedding-revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 \
  --generator-repo unsloth/Qwen3-4B-Instruct-2507-GGUF \
  --generator-file Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
  --generator-revision a06e946bb6b655725eafa393f4a9745d460374c9 \
  --generator-sha256 3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597

printf '%s\n' \
  '53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db  models/embedding/model.safetensors' \
  'be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037  models/embedding/tokenizer.json' | sha256sum -c -

mkdir -p models/runtime
curl -fL https://github.com/ggml-org/llama.cpp/releases/download/b13516/llama-b13516-bin-ubuntu-x64.tar.gz \
  -o models/llama-b13516-bin-ubuntu-x64.tar.gz
printf '%s\n' '134b9f01012e0fc317a8cea0bf80dc5702a6a1869253f76d30568a967a64e645  models/llama-b13516-bin-ubuntu-x64.tar.gz' | sha256sum -c -
tar -xzf models/llama-b13516-bin-ubuntu-x64.tar.gz -C models/runtime
```

In a dedicated terminal run (from the repo root):

```bash
source .venv/bin/activate
set -a; source .env; set +a
LLAMA_SERVER="$(find "$PWD/models/runtime" -type f -name llama-server -print -quit)"
test -n "$LLAMA_SERVER"
export LD_LIBRARY_PATH="$(dirname "$LLAMA_SERVER"):${LD_LIBRARY_PATH:-}"
"$LLAMA_SERVER" -m models/generator/Qwen3-4B-Instruct-2507-Q4_K_M.gguf \
  -c 4096 -t 2 --host 127.0.0.1 --port 8080 --alias local
```

Keep that terminal running. Another terminal: export .env, activate the venv and run `curl -fsS http://127.0.0.1:8080/health` and `make smoke`. Model smoke is real inference, not the quality suite. Do not expose port 8080 publicly.

## 4. Start the database, API, workers and UI

```bash
source .venv/bin/activate
set -a; source .env; set +a
docker compose up -d --wait db
make migrate
make seed
```

The seed inserts 24 synthetic documents across Northstar Services and Harbor Labs, with deliberately different permissions. It is insert-only: running seed again does not undo a simulated revocation or deletion. The migration uses the admin connection; normal runtime uses the separate kw_app role.

Open three terminals at the root. In each, run `source .venv/bin/activate; set -a; source .env; set +a`, then one of:

```bash
make api
make worker
make web
```

Visit http://127.0.0.1:5173. Wait for Source verified and document indexing to finish before asking. For a fresh index, the sync worker downloads nothing from an external account; it reads synthetic data and constructs real embeddings.

| Account | Tenant | Role |
| --- | --- | --- |
| mina | Northstar | reader |
| arun | Northstar | source admin |
| lee | Harbor | reader |

Password for all three: `local-demo-only-2026` if using step 2. See [walkthrough](walkthrough.md).

Stop services with Ctrl+C in their respective terminals, then `docker compose stop db`. Do not remove the DB volume unless intentionally discarding the local synthetic workspace.

## 5. Tests (separate database)

Pure tests and frontend verification:

```bash
make test
npm test --prefix web
npm run build --prefix web
```

For real PostgreSQL integration tests and browser tests, open a **separate shell** after loading .env, stop the normal API/worker/web processes, and create an explicitly isolated test DB (once):

```bash
docker compose exec -T db createdb -U kw_admin kw_test
export KW_PROFILE=test KW_TEST_DATABASE=1
export DATABASE_URL="postgresql+psycopg://kw_admin:$KW_DB_PASSWORD@127.0.0.1:5432/kw_test"
export KW_MIGRATION_DATABASE_URL="$DATABASE_URL"
alembic upgrade head
python -m pytest
```

The integration suite truncates tenant data in the explicitly marked kw_test database and checks role/RLS separately with a non-superuser probe. Never point these commands at the demo database or shared data. Install Chromium with `cd web && npx playwright install --with-deps chromium && cd ..`. For browser verification, reset the synthetic test fixture after pytest (only while the shell is explicitly set to kw_test):

```bash
python - <<'PY'
import os
from server.db import tx, execute
assert os.environ["KW_PROFILE"] == "test"
assert os.environ["KW_TEST_DATABASE"] == "1"
assert os.environ["DATABASE_URL"].endswith("/kw_test")
with tx() as c:
    execute(c, "TRUNCATE tenant CASCADE")
PY
python -m server.seed seed
```

Start the API (`make api`), deterministic worker (`python -m tests.browser_worker`) and Vite (`make web`) in three separate test-configured shells, then `npm run test:browser --prefix web`. Browser output is not model quality evidence. Test credentials follow KW_LOCAL_PASSWORD in your local environment. Return to local profile by opening fresh shells and exporting the original .env.

## 6. Real evaluation (clean synthetic corpus, local profile)

Use a fresh seed, real model server and sync worker. Do not run on mutated/deleted fixture data; the evaluator checks exact corpus IDs. Keep the answer worker idle while evaluating direct inference.

```bash
export KW_SYNTHETIC_EVAL=1 KW_GENERATOR_CANDIDATE=strong
export KW_COMMIT="$(git rev-parse HEAD)"
python -m eval.run --split holdout
python -m eval.run --split dev --generation
python -m eval.quality_gate dev strong
python -m eval.run --dataset eval/datasets/v2.json --split holdout --generation
python -m eval.quality_gate holdout strong
```

Run each candidate/split once per clean evidence directory when using the quality gate; it rejects ambiguous matching manifests. The v2 holdout has now been opened and is a regression set for future work, not an unseen tuning set. Outputs are in ignored evidence/runs; preserve negative results and only share declared synthetic cases. See [verification](evidence.md) and [evaluation protocol](evaluation.md).
