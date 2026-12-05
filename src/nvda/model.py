from __future__ import annotations
import hashlib, json, os
from pathlib import Path
import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.dummy import DummyClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, brier_score_loss
from .data import make_supervised, canonical_hash
from .config import settings

MODEL_FILE = "nvda_model.joblib"

def sha256_file(path: str | Path) -> str:
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return h.hexdigest()

def evaluate(y, prob):
    pred=(np.asarray(prob)>0.5).astype(int)
    return {"accuracy":float(accuracy_score(y,pred)),"balanced_accuracy":float(balanced_accuracy_score(y,pred)),"brier":float(brier_score_loss(y,prob))}

def train_model(frame, artifact_dir: str | Path | None=None, tracking: bool=True):
    X,y,rows=make_supervised(frame)
    if len(X)<settings.min_train_rows: raise ValueError(f"Need at least {settings.min_train_rows} labeled rows; got {len(X)}")
    split=max(1,int(len(X)*0.8))
    if split>=len(X): split=len(X)-1
    Xtr,Xv=X.iloc[:split],X.iloc[split:]; ytr,yv=y.iloc[:split],y.iloc[split:]
    model=HistGradientBoostingClassifier(max_iter=120, learning_rate=0.05, max_leaf_nodes=7, l2_regularization=1.0, random_state=42)
    model.fit(Xtr,ytr)
    prob=model.predict_proba(Xv)[:,1]
    metrics=evaluate(yv,prob)
    baseline=DummyClassifier(strategy="prior").fit(Xtr,ytr)
    base_prob=baseline.predict_proba(Xv)[:,1]
    metrics["baseline_brier"]=float(brier_score_loss(yv,base_prob))
    out=Path(artifact_dir or settings.artifact_path); out.mkdir(parents=True,exist_ok=True)
    path=out/MODEL_FILE
    joblib.dump({"model":model,"features":list(X.columns),"version":f"nvda-{sha256_file(path)[:8] if path.exists() else 'candidate'}"},path)
    digest=sha256_file(path)
    manifest={"model_path":str(path),"model_sha256":digest,"trained_through":str(frame.loc[rows.index[split-1] + 1, "date"]) if rows.index[split-1] + 1 in frame.index else str(rows.date.iloc[split-1]),"n_train":len(Xtr),"n_validation":len(Xv),"metrics":metrics,"feature_names":list(X.columns)}
    (out/"model_manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    run_id=None
    if tracking:
        try:
            import mlflow
            mlflow.set_tracking_uri(settings.mlflow_tracking_uri); mlflow.set_experiment("nvda-market-intelligence")
            with mlflow.start_run() as run:
                mlflow.log_params({"model":"HistGradientBoostingClassifier","train_rows":len(Xtr),"validation_rows":len(Xv),"feature_count":X.shape[1],"split":"chronological_80_20"})
                mlflow.log_metrics(metrics); mlflow.log_artifact(str(path)); mlflow.log_artifact(str(out/"model_manifest.json")); run_id=run.info.run_id
        except Exception:
            # Training remains usable offline if the tracking service is temporarily unavailable.
            run_id=None
    manifest["mlflow_run_id"]=run_id
    (out/"model_manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    return manifest

def load_model(path: str | Path | None=None):
    p=Path(path or (Path(settings.artifact_path)/MODEL_FILE))
    if not p.exists(): return None
    return joblib.load(p)

def predict(bundle, frame):
    from .data import validate_bars
    df=validate_bars(frame)
    # Reuse the same feature calculations; final row is available for inference without a label.
    import pandas as pd
    from .data import FEATURES
    close=df.close.astype(float); volume=df.volume.astype(float)
    x=pd.DataFrame(index=df.index)
    x["ret_1"]=close.pct_change(1); x["ret_2"]=close.pct_change(2); x["ret_5"]=close.pct_change(5)
    x["range_pct"]=(df.high-df.low)/close; x["body_pct"]=(df.close-df.open)/df.open
    x["volatility_5"]=close.pct_change().rolling(5).std(); x["volume_change"]=volume.pct_change().replace([np.inf,-np.inf],np.nan)
    m=volume.rolling(20).mean(); s=volume.rolling(20).std(); x["volume_z20"]=(volume-m)/s.replace(0,np.nan)
    x=x.dropna()
    if x.empty: raise ValueError("INSUFFICIENT_DATA")
    return float(bundle["model"].predict_proba(x[bundle["features"]].iloc[[-1]])[0,1])
