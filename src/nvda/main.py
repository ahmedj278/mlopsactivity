import threading
from .api import app
from .config import settings
from .agent import run_listener

@app.on_event("startup")
def start_agent():
    if settings.data_mode.lower()=="replay":
        threading.Thread(target=run_listener,daemon=True,name="replay-agent").start()
