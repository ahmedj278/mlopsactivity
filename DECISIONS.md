# Engineering decisions and risks

- **Model:** CPU-only HistGradientBoostingClassifier; selected as a compact nonlinear tabular baseline. Compare it against a prior-probability baseline using a chronological 80/20 holdout and Brier score, accuracy and balanced accuracy.
- **Features:** lagged close returns, intraday range/body, rolling volatility and volume behavior. No future values, external market feeds or calendar-derived next-session guesses.
- **Label:** close(t+1) > close(t); ties are DOWN. Final visible row is unlabeled and excluded from fitting.
- **Drift:** standardized mean shift in recent one-day returns against earlier history. Threshold 0.20 and 20-observation recent window are initial fixed policy values; evaluate their sensitivity on the supplied data before freeze.
- **Promotion:** candidate validation Brier score must be no worse than incumbent by more than 0.02. Preserve incumbent on rejection. This first implementation needs a separately persisted incumbent evaluation manifest for fully comparable candidate gates.
- **Replay:** central API is contacted only in replay mode. Persist exact payload before POST and retry identical payload. Do not invent future bars or submit truth.
- **Deployment:** Azure Ubuntu VM with Docker Compose keeps the required multi-service topology. Restrict Grafana, Prometheus, MLflow and Alertmanager ports with Azure NSG; expose only the API if the instructor requires it.
- **Known risks to close before grading:** validate all server edge cases against a local mock; implement mature-label performance drift and pending evidence retry/cutoff; verify Slack receiver secret mounting; test process restart and event deadline handling. See README for remaining integration work.
