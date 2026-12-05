from __future__ import annotations
import hashlib, json, time
from datetime import datetime, timezone
from pathlib import Path
import requests
import pandas as pd
from .config import settings
from .data import validate_bars, canonical_hash, DataValidationError, make_supervised
from .model import load_model, predict, train_model, sha256_file
from .store import store
from .monitoring import *

class CentralClient:
    def __init__(self):
        self.base=settings.market_api_url.rstrip("/")
        self.session=requests.Session(); self.session.headers.update({"Authorization":f"Bearer {settings.market_api_token}","Content-Type":"application/json"})
    def get(self,path,params=None):
        r=self.session.get(self.base+path,params=params,timeout=10); r.raise_for_status(); return r.json()
    def post(self,path,payload):
        r=self.session.post(self.base+path,json=payload,timeout=10); return r

def utcnow(): return datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
def event_log(action,outcome,event_id=None,details=None,model_version=None):
    obj={"timestamp_utc":utcnow(),"roll_no":settings.roll_no,"session_id":settings.session_id or None,"event_id":event_id,"action":action,"outcome":outcome,"model_version":model_version,"details":details or {}}
    store.log_jsonl("agent_events.jsonl",obj); store.set("last_action",action)
    return obj

def evidence(client, obj):
    if settings.data_mode!="replay": return
    payload={"schema_version":"1.0","roll_no":settings.roll_no,"session_id":obj.get("session_id") or settings.session_id,"event_id":obj.get("event_id"),"evidence_id":hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()[:32],"timestamp_utc":utcnow(),"action":obj["action"],"outcome":obj["outcome"],"model_version":obj["model_version"],"details":obj["details"]}
    try:
        r=client.post("/v1/agent-events",payload)
        store.log_jsonl("agent_receipts.jsonl",{"timestamp_utc":utcnow(),"payload":payload,"http_status":r.status_code,"receipt":r.json() if r.content else None,"error":None if r.ok else r.text})
    except Exception as exc: store.log_jsonl("agent_receipts.jsonl",{"timestamp_utc":utcnow(),"payload":payload,"http_status":None,"receipt":None,"error":str(exc)})

def drift_stat(frame):
    """PSI-like mean standardized shift on recent one-day returns vs historical returns."""
    r=frame.close.pct_change().dropna()
    if len(r)<settings.drift_min_window*2: return 0.0
    ref=r.iloc[:-settings.drift_min_window]; cur=r.iloc[-settings.drift_min_window:]
    scale=max(float(ref.std()),1e-6)
    return abs(float(cur.mean()-ref.mean()))/scale

def send_slack(message):
    if settings.slack_webhook_url:
        try: requests.post(settings.slack_webhook_url,json={"text":message},timeout=5).raise_for_status()
        except Exception: pass

def process_event(client, session, raw):
    event_id=session["event_id"]; session_id=session["session_id"]; as_of=session["as_of"]
    existing=store.get_event(session_id,event_id)
    if existing:
        if existing["receipt"]: return
        # A pending event must retry its exact durable payload, never recompute it.
        submit(client,session,existing["payload"]); return
    bars=raw.get("bars",[])
    snapshot_dir=Path(settings.evidence_path)/"snapshots"; snapshot_dir.mkdir(parents=True,exist_ok=True)
    (snapshot_dir/f"{event_id}.json").write_text(json.dumps(raw,sort_keys=True,indent=2),encoding="utf-8")
    try:
        if raw.get("session_id")!=session_id or raw.get("event_id")!=event_id or raw.get("as_of")!=as_of: raise DataValidationError("Snapshot identity mismatch")
        df=validate_bars(pd.DataFrame(bars))
        if df.date.iloc[-1]!=as_of: raise DataValidationError("Latest bar does not match as_of")
    except Exception as exc:
        VALIDATION_FAILURES.inc(); event_log("VALIDATE","FAILED",event_id,{"reason":str(exc)}); evidence(client,store.get("last_action") if False else {"action":"VALIDATE","outcome":"FAILED","event_id":event_id,"session_id":session_id,"model_version":None,"details":{"reason":str(exc)}})
        payload=abstention(session,event_id,"INVALID_DATA",None,None,None,False)
        submit(client,session,payload); return
    event_log("VALIDATE","PASSED",event_id,{"rows":len(df)})
    try: data_hash=canonical_hash(bars)
    except Exception: data_hash=None
    model=load_model(); drift=drift_stat(df); detected=drift>=settings.drift_threshold; DRIFT.set(1 if detected else 0)
    event_log("DRIFT_CHECK","DETECTED" if detected else "CLEAR",event_id,{"statistic":drift,"threshold":settings.drift_threshold,"window":settings.drift_min_window},(model or {}).get("version"))
    evidence(client,{"action":"DRIFT_CHECK","outcome":"DETECTED" if detected else "CLEAR","event_id":event_id,"session_id":session_id,"model_version":(model or {}).get("version"),"details":{"statistic":drift,"threshold":settings.drift_threshold,"window":settings.drift_min_window}})
    if detected:
        send_slack(f"NVDA drift detected for {event_id}: statistic={drift:.4f}")
        event_log("RETRAIN_REQUESTED","TRIGGERED",event_id,{"drift_statistic":drift})
        evidence(client,{"action":"RETRAIN_REQUESTED","outcome":"TRIGGERED","event_id":event_id,"session_id":session_id,"model_version":(model or {}).get("version"),"details":{"statistic":drift}})
        try:
            # The last row has no mature next-day label and is excluded by make_supervised.
            candidate=train_model(df,Path(settings.artifact_path)/"candidate",tracking=True)
            event_log("QUALITY_CHECK","CANDIDATE_EVALUATED",event_id,candidate["metrics"],None)
            evidence(client,{"action":"QUALITY_CHECK","outcome":"EVALUATED","event_id":event_id,"session_id":session_id,"model_version":(model or {}).get("version"),"details":candidate})
            incumbent_path=Path(settings.artifact_path)/"model_manifest.json"
            incumbent=json.loads(incumbent_path.read_text()) if incumbent_path.exists() else None
            passed=incumbent is None or candidate["metrics"]["brier"] <= incumbent["metrics"]["brier"]+settings.promotion_brier_tolerance
            if passed:
                import shutil
                shutil.copy2(Path(settings.artifact_path)/"candidate"/"nvda_model.joblib",Path(settings.artifact_path)/"nvda_model.joblib")
                shutil.copy2(Path(settings.artifact_path)/"candidate"/"model_manifest.json",incumbent_path)
                RETRAINS.labels(outcome="promoted").inc(); event_log("PROMOTE","PROMOTED",event_id,candidate)
                evidence(client,{"action":"PROMOTE","outcome":"PROMOTED","event_id":event_id,"session_id":session_id,"model_version":candidate.get("model_sha256"),"details":{"candidate":candidate,"serving_model_sha256":sha256_file(Path(settings.artifact_path)/"nvda_model.joblib")}})
            else:
                RETRAINS.labels(outcome="rejected").inc(); event_log("REJECT","QUALITY_GATE_FAILED",event_id,candidate)
                evidence(client,{"action":"REJECT","outcome":"QUALITY_GATE_FAILED","event_id":event_id,"session_id":session_id,"model_version":(model or {}).get("version"),"details":candidate})
        except Exception as exc:
            RETRAINS.labels(outcome="failed").inc(); event_log("TRAIN","BLOCKED_OR_FAILED",event_id,{"reason":str(exc)})
    model=load_model()
    if model is None: payload=abstention(session,event_id,"MODEL_UNAVAILABLE",data_hash,None,None,detected)
    else:
        try:
            p=predict(model,df); payload={"schema_version":"1.0","roll_no":settings.roll_no,"session_id":session_id,"event_id":event_id,"symbol":"NVDA","as_of":as_of,"target_date":session["next_session"],"status":"PREDICTED","direction":"UP" if p>0.5 else "DOWN","probability_up":p,"model_version":model.get("version") or "nvda-current","model_sha256":sha256_file(Path(settings.artifact_path)/"nvda_model.joblib"),"trained_through":json.loads((Path(settings.artifact_path)/"model_manifest.json").read_text()).get("trained_through"),"data_sha256":data_hash,"drift_detected":bool(detected),"reason_code":"OK"}
        except Exception: payload=abstention(session,event_id,"INSUFFICIENT_DATA",data_hash,None,None,detected)
    submit(client,session,payload)

def abstention(session,event_id,reason,data_hash,model_version,model_hash,drift):
    return {"schema_version":"1.0","roll_no":settings.roll_no,"session_id":session["session_id"],"event_id":event_id,"symbol":"NVDA","as_of":session["as_of"],"target_date":session.get("next_session"),"status":"ABSTAINED","direction":None,"probability_up":None,"model_version":model_version,"model_sha256":model_hash,"trained_through":None,"data_sha256":data_hash,"drift_detected":bool(drift),"reason_code":reason}

def submit(client,session,payload):
    sid,eid=session["session_id"],session["event_id"]; store.save_payload(sid,eid,payload)
    # Persist the exact envelope before the first network attempt. Retries reuse it.
    for attempt in range(1,5):
        try:
            r=client.post("/v1/predictions",payload)
            receipt=r.json() if r.content else None
            store.log_jsonl("predictions.jsonl",{"timestamp_utc":utcnow(),"roll_no":settings.roll_no,"session_id":sid,"event_id":eid,"attempt_no":attempt,"payload":payload,"http_status":r.status_code,"receipt":receipt if r.ok else None,"error":None if r.ok else r.text})
            if r.status_code in (200,201):
                store.save_receipt(sid,eid,receipt); store.set("last_receipt_id",receipt.get("receipt_id")); store.set("last_event_id",eid); store.set("agent_state","SUBMITTED")
                PREDICTIONS.labels(status=payload["status"]).inc(); return
            if r.status_code not in (429,500,502,503,504): SUBMISSION_FAILURES.inc(); return
            time.sleep(min(2**attempt,8))
        except Exception as exc:
            SUBMISSION_FAILURES.inc(); store.log_jsonl("predictions.jsonl",{"timestamp_utc":utcnow(),"roll_no":settings.roll_no,"session_id":sid,"event_id":eid,"attempt_no":attempt,"payload":payload,"http_status":None,"receipt":None,"error":str(exc)}); time.sleep(min(2**attempt,8))

def run_listener():
    if settings.data_mode!="replay": return
    if not settings.market_api_url or not settings.market_api_token or not settings.session_id: raise RuntimeError("Replay mode requires MARKET_API_URL, MARKET_API_TOKEN and SESSION_ID")
    client=CentralClient(); store.set("agent_state","LISTENING")
    while True:
        try:
            session=client.get("/v1/session")
            phase=session.get("phase")
            if phase=="FINISHED": store.set("agent_state","FINISHED"); break
            if phase=="OPEN" and session.get("event_id"):
                raw=client.get("/v1/bars",{"limit":settings.bars_limit}); process_event(client,session,raw)
            time.sleep(max(1,int(session.get("poll_seconds") or settings.poll_seconds)))
        except Exception as exc:
            event_log("ERROR","POLL_FAILED",details={"error":str(exc)}); time.sleep(settings.poll_seconds)
