from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
PREDICTIONS=Counter("nvda_predictions_total","Accepted predictions",["status"])
VALIDATION_FAILURES=Counter("nvda_data_validation_failures_total","Rejected data snapshots")
DRIFT=Gauge("nvda_drift_detected","Whether current drift alert is active")
RETRAINS=Counter("nvda_model_retrains_total","Retraining outcomes",["outcome"])
LATENCY=Histogram("nvda_prediction_latency_seconds","Event processing duration")
SUBMISSION_FAILURES=Counter("nvda_submission_failures_total","Central submission failures")
