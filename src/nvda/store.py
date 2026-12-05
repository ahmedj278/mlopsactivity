import json, sqlite3
from pathlib import Path
from datetime import datetime, timezone
from .config import settings

class Store:
    def __init__(self):
        Path(settings.evidence_path).mkdir(parents=True,exist_ok=True)
        self.db=Path(settings.evidence_path)/"state.sqlite3"
        with self.connect() as c:
            c.execute("CREATE TABLE IF NOT EXISTS events(session_id TEXT,event_id TEXT,payload TEXT,receipt TEXT,PRIMARY KEY(session_id,event_id))")
            c.execute("CREATE TABLE IF NOT EXISTS kv(key TEXT PRIMARY KEY,value TEXT)")
    def connect(self): return sqlite3.connect(self.db,timeout=30)
    def get_event(self,s,e):
        with self.connect() as c: r=c.execute("SELECT payload,receipt FROM events WHERE session_id=? AND event_id=?",(s,e)).fetchone()
        return ({"payload":json.loads(r[0]),"receipt":json.loads(r[1]) if r[1] else None} if r else None)
    def save_payload(self,s,e,payload):
        with self.connect() as c: c.execute("INSERT OR IGNORE INTO events(session_id,event_id,payload) VALUES(?,?,?)",(s,e,json.dumps(payload,sort_keys=True)))
    def save_receipt(self,s,e,receipt):
        with self.connect() as c: c.execute("UPDATE events SET receipt=? WHERE session_id=? AND event_id=?",(json.dumps(receipt),s,e))
    def latest(self):
        with self.connect() as c: r=c.execute("SELECT payload FROM events ORDER BY rowid DESC LIMIT 1").fetchone()
        return json.loads(r[0]) if r else None
    def log_jsonl(self,name,obj):
        p=Path(settings.evidence_path)/name
        with p.open("a",encoding="utf-8") as f: f.write(json.dumps(obj,sort_keys=True,default=str)+"\n")
    def set(self,k,v):
        with self.connect() as c: c.execute("INSERT INTO kv VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(k,json.dumps(v)))
    def get(self,k,default=None):
        with self.connect() as c: r=c.execute("SELECT value FROM kv WHERE key=?",(k,)).fetchone()
        return json.loads(r[0]) if r else default
store=Store()
