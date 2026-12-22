# Knowledge Workspace

[Browse the application source](https://github.com/gpower-crypto/knowledge-workspace/tree/implementation/integrated-candidate) · [Run locally](#run-locally)

**Find answers in the documents you are allowed to read.**

Knowledge Workspace is a permission-aware document assistant for teams. Ask questions about policies, inspect the exact supporting passages, browse accessible documents, and revisit previous answers. The system abstains when evidence is insufficient and invalidates affected answers when source permissions or document versions change.

Built with Python/FastAPI, PostgreSQL + pgvector, React/TypeScript and entirely local model inference. The local environment uses two synthetic organizations and a stateful Google Drive simulator; a bounded real Drive adapter is implemented for connecting external accounts. The local setup requires no Google credentials.

![Knowledge Workspace: answer and supporting evidence](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/docs/assets/answer-desktop.png?raw=true)

*Actual application capture from the API-connected Playwright verification run, using deterministic test-model output. Actual model evaluation is separate.*

## Product walkthrough

1. **Ask:** sign in as Mina and ask “What is the reimbursement deadline?” Inspect the cited passage in the PDF and its location.
2. **Library:** browse the documents available to Mina. Finance-only documents are absent; a separate authorized account can access them.
3. **Abstention:** ask about an absent policy (e.g. employee parking). The verified local model returns no answer when the supporting evidence is missing.
4. **History and source operations:** sign in as Arun, ask about the finance review code, then simulate permission revocation. The application hides the previous answer and its citations; source admins can monitor/retry synchronization.

<img src="https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/docs/assets/evidence-mobile.png?raw=true" alt="Mobile evidence drawer showing a source passage and highlighted citation" width="300">

[Follow the walkthrough](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/docs/walkthrough.md) · [View actual model API evidence and evaluation results](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/docs/evidence.md)

## Engineering at a glance

```mermaid
flowchart LR
    UI["React workspace"] --> API["FastAPI / sessions + authorization"]
    API --> DB[("PostgreSQL + pgvector")]
    API --> Q["Durable job queue"]
    Q --> W["Sync / answer workers"]
    S["Drive simulator / bounded Drive adapter"] --> W
    W --> DB
    W --> M["MiniLM embeddings"]
    W --> L["Local Qwen3 4B inference"]
    DB --> API
```

- **Ingestion:** isolated PDF/text extraction, token-aware chunks, stable document/version IDs and 384-dimensional embeddings.
- **Retrieval:** permission-scoped SQL, PostgreSQL full-text search, exact cosine vector ranking and reciprocal rank fusion. No unrestricted candidate set passed to the model.
- **Answers:** model-selected verbatim extracts, exact citation validation, conservative abstention and version/permission checks both before model context and before release. All context dependencies govern historical visibility.
- **Operations:** leased/fenced jobs, idempotency, incremental and full synchronization, tombstones and fail-closed source freshness. Separate runtime and migration database roles; tenant RLS is defense in depth.

[Architecture, data flow and trade-offs](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/docs/architecture.md) · [Drive integration boundary](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/docs/drive-implementation.md)

## Measured results

Recorded on GitHub-hosted Linux CPU runners at application checkpoint `92e64e437ccbb85fcb690476715eeebf276f22a0`, December 19, 2026. All measurements below use the declared synthetic corpus, not production traffic.

| Final frozen holdout (20 questions) | Lexical | Hybrid |
| --- | ---: | ---: |
| Document Recall@5 (14 answerable cases) | 92.86% | **100%** |
| MRR@5 | 0.9286 | **0.9643** |
| Retrieval p95 (including query embedding for hybrid) | 5.17 ms | 24.24 ms |

| Actual Qwen3 4B Q4_K_M inference | Result |
| --- | ---: |
| Answerable questions answered / required atoms covered | 14/14 |
| Unanswerable questions correctly abstained | 6/6 |
| Relevant citations / exact source validity | 14/14 |
| Detected retrieval, raw-model and released-answer canary exposures | 0 on tested cases |
| Generation latency, median / p95 | 18.36 s / 20.95 s |
| Real API question-to-citation smoke | Passed, 22.57 s |

The stronger 4B model was selected after the 1.5B model failed development citation relevance (66.7%) and abstention (25%). Both were tested with the same extractive contract; the 4B model achieved 100% on both development metrics before the final holdout was opened. The smaller-model failures remain in the evidence.

**Integrated verification:** 20 Python tests, 2 frontend tests, 2 Playwright journeys, fresh migrations and TypeScript/Vite production build passed. [Integrated CI](https://github.com/gpower-crypto/knowledge-workspace/actions/runs/50506661135) · [Actual-model CI](https://github.com/gpower-crypto/knowledge-workspace/actions/runs/50506661142) · [Retained raw evaluation ZIP](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/evidence/verified/50506661142-results.zip).

## Run locally

```bash
git clone --branch implementation/integrated-candidate https://github.com/gpower-crypto/knowledge-workspace.git
cd knowledge-workspace
```

### 1. Prerequisites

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

### 2. Generate local-only configuration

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

### 3. Download the exact verified model artifacts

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

### 4. Start the database, API, workers and UI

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

Password for all three: `local-demo-only-2026` if using step 2. See [walkthrough](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/docs/walkthrough.md).

Stop services with Ctrl+C in their respective terminals, then `docker compose stop db`. Do not remove the DB volume unless intentionally discarding the local synthetic workspace.

### 5. Tests (separate database)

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

### 6. Real evaluation (clean synthetic corpus, local profile)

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

Run each candidate/split once per clean evidence directory when using the quality gate; it rejects ambiguous matching manifests. The v2 holdout has now been opened and is a regression set for future work, not an unseen tuning set. Outputs are in ignored evidence/runs; preserve negative results and only share declared synthetic cases. See [verification](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/docs/evidence.md) and [evaluation protocol](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/docs/evaluation.md).

## Explore the implementation

| Area | Location |
| --- | --- |
| API, session and permission boundaries | [server/main.py](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/server/main.py), [server/access.py](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/server/access.py) |
| Source adapter, synchronization, extraction | [server/drive.py](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/server/drive.py), [server/drive_runtime.py](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/server/drive_runtime.py), [server/sync.py](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/server/sync.py), [server/ingest.py](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/server/ingest.py) |
| Retrieval, local inference, grounded answers | [server/retrieval.py](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/server/retrieval.py), [server/model.py](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/server/model.py), [server/answers.py](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/server/answers.py) |
| Durable jobs and database migrations | [server/jobs.py](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/server/jobs.py), [server/migrations](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/server/migrations) |
| Frontend | [web/src](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/web/src) |
| Regressions, evaluation and pinned artifacts | [tests](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/tests), [eval](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/eval), [models-manifest.json](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/models-manifest.json) |

[Verification and evidence](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/docs/evidence.md)

## Application scope

The local application supports English text PDFs and Google Docs from a single configured folder. The reported holdout consists of 20 author-labeled synthetic questions; it is a regression benchmark, not an independent or representative measure of production quality. External Google OAuth configuration and hosting are separate from the local runtime. [Hosting architecture](https://github.com/gpower-crypto/knowledge-workspace/blob/implementation/integrated-candidate/docs/hosting-direction.md).
