# Engineering plan

1. Establish repository, configuration, reproducible environment and test baseline.
2. Validate the instructor's OHLCV CSV; create past-only features and next-session labels.
3. Train a CPU model with chronological holdout; log metrics and artifacts to MLflow.
4. Version source data with DVC and retain hashes/manifests.
5. Implement the required local API and replay listener with authenticated, idempotent submissions.
6. Add drift monitoring, retraining, promotion/rejection and rollback evidence.
7. Add Prometheus/Grafana/Alertmanager, Slack delivery, Compose persistence and CI/CD.
8. Verify offline mode, replay mock contract, failure recovery and Azure deployment.

The plan will be updated as implementation and test evidence are produced. No replay credentials or hidden replay data are available during development.
