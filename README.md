# NVDA Market Intelligence

CPU-only, Docker Compose MLOps service for predicting whether NVIDIA (NVDA) closes higher on the next trading session. It is a simulated research system, not investment advice or an order execution system.

## Current implementation status

This repository is an initial implementation scaffold aligned to Student Pack v2.0. It includes OHLCV validation, leakage-aware next-session labels, a chronological model evaluation, MLflow tracking, FastAPI endpoints, a replay polling/submission worker, durable SQLite event state, JSONL traces, Prometheus metrics, Grafana provisioning, Alertmanager configuration, Docker Compose and GitHub Actions. **Do not treat it as grading-ready until the instructor CSV is added and the verification checklist below is completed.**

## Required input

Place the instructor's complete CSV at `data/nvda.csv`. Required columns: `date,open,high,low,close,volume`. Do not use a public market feed or synthetic data for the graded replay. The application deliberately does not include a fabricated dataset.

## Local setup

```bash
cp .env.example .env
# Edit ROLL_NO with your exact institutional roll number.
# Keep DATA_MODE=offline for development.
pip install -e '.[test]'
make test
make train
```

For a clean container deployment:

```bash
cp .env.example .env
# Set ROLL_NO and leave DATA_MODE=offline.
docker compose up --build -d
```

API: `http://localhost:8000/health`, `/ready`, `/prediction/latest`, `/metrics`, `/agent/status`. Grafana: `http://localhost:3000`; Prometheus: `http://localhost:9090`; MLflow: `http://localhost:5000`.

## Replay configuration

Only when the instructor supplies credentials, set `DATA_MODE=replay`, `MARKET_API_URL` (base URL without `/v1`), `MARKET_API_TOKEN`, and `SESSION_ID`. Keep secrets in the untracked `.env`. Restart with `docker compose up -d --force-recreate api`. The listener polls `/v1/session`, fetches `/v1/bars`, validates identity, and submits to `/v1/predictions`. No central calls occur in offline mode.

## Azure deployment

Use an Ubuntu LTS Azure VM sized for the Compose stack (start with 2 vCPU / 8 GB RAM if your student credit and region allow). Install Docker Engine and the Compose plugin, clone the repository, add `data/nvda.csv`, create `.env`, then run `docker compose up --build -d`. Use an Azure Network Security Group to allow SSH only from your IP. Open port 8000 only if the instructor needs to inspect the student API; do not expose Grafana, Prometheus, MLflow or Alertmanager publicly. Create `secrets/slack_webhook_url` containing only the Slack incoming-webhook URL (one line); the directory is git-ignored and mounted read-only into Alertmanager. Attach persistent managed storage or retain named Docker volumes; back up `/evidence`, `/artifacts`, and MLflow data. Azure VM pricing and student-credit eligibility vary by region and subscription; check the portal before provisioning.

## DVC

Initialize after adding the real dataset:

```bash
dvc init
dvc add data/nvda.csv
git add .dvc .gitignore data/nvda.csv.dvc
git commit -m 'Track initial NVDA dataset snapshot'
```

Configure a DVC remote backed by an accessible Azure Blob container or other instructor-approved storage, then `dvc push`. Add the changed snapshot as a second DVC version after the replay/development data changes. Do not commit private credentials.

## Required work before final freeze

1. Add the actual dataset; run training and retain MLflow run ID, DVC revision, SHA-256 and validation metrics.
2. Compare model and baseline, inspect class balance, calibration and chronological robustness; freeze justified model and drift thresholds in `DECISIONS.md`.
3. Add a local mock server and contract tests for WAITING/OPEN/CLOSED/FINISHED, malformed/repaired snapshots, 401/403/409/422/429/503, deadlines, duplicate events, timeout retries and restart recovery.
4. Complete mature-label performance monitoring, retraining when labels are insufficient, candidate-vs-incumbent evaluation on identical chronological windows, actual rollback and evidence retry until `evidence_deadline_utc`.
5. Mount the Alertmanager Slack webhook secret correctly and demonstrate a real test alert; verify dashboard panels and alert delivery evidence.
6. Complete DVC remote, prompt log, `challenge.md`, `submission.json`, model manifest and individualized exercise evidence.
7. Run `docker compose down` (without `-v`) and verify persistent state survives restart.

## Evidence and security

Evidence is written under `/evidence`; models under `/artifacts`. Never commit `.env`, tokens, Slack webhook URLs or replay secrets. Keep `predictions.jsonl`, `agent_events.jsonl`, central receipts, raw snapshots, model files and manifests. The local logs support verification but do not replace instructor API receipts.
