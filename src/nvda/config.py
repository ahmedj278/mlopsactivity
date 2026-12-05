from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    roll_no: str = "CHANGE-ME"
    data_mode: str = "offline"
    dataset_path: str = "/data/nvda.csv"
    market_api_url: str = ""
    market_api_token: str = ""
    session_id: str = ""
    poll_seconds: int = 5
    bars_limit: int = 750
    evidence_path: str = "/evidence"
    artifact_path: str = "/artifacts"
    mlflow_tracking_uri: str = "http://mlflow:5000"
    slack_webhook_url: str = ""
    min_train_rows: int = 60
    drift_threshold: float = 0.20
    drift_min_window: int = 20
    retrain_min_rows: int = 60
    promotion_brier_tolerance: float = 0.02

settings = Settings()
