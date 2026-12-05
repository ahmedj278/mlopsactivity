from fastapi import FastAPI, Response, HTTPException
from .config import settings
from .model import load_model
from .store import store
from .monitoring import *
app=FastAPI(title="NVDA Market Intelligence",version="1.0.0")
@app.get("/health")
def health(): return {"status":"ok","roll_no":settings.roll_no}
@app.get("/ready")
def ready():
    bundle=load_model()
    if bundle is None: raise HTTPException(503,detail={"ready":False,"model_version":None})
    return {"ready":True,"model_version":bundle.get("version")}
@app.get("/prediction/latest")
def latest():
    p=store.latest()
    if p is None: raise HTTPException(404,"No prediction attempted")
    return p
@app.get("/metrics")
def metrics(): return Response(generate_latest(),media_type=CONTENT_TYPE_LATEST)
@app.get("/agent/status")
def agent_status():
    return {"roll_no":settings.roll_no,"last_event_id":store.get("last_event_id"),"state":store.get("agent_state","IDLE"),"last_action":store.get("last_action"),"model_version":(load_model() or {}).get("version"),"drift_detected":bool(DRIFT._value.get()),"last_receipt_id":store.get("last_receipt_id")}
