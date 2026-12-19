import csv, os, re
import requests
import railradar          # loads .env first
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from db import save_status, latest, avg_delay
from providers import get_provider

app = FastAPI(title="Train chatbot API (unofficial)")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"])
provider = get_provider()
FRESH = timedelta(minutes=10)

def load_schedule(path="data/schedule.csv"):
    """CSV: train_no,train_name,station,arrival,departure,seq (open data; credit source)."""
    rows = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.setdefault(r["train_no"], []).append(r)
    return rows

try: SCHEDULE = load_schedule()
except FileNotFoundError: SCHEDULE = {}

@app.get("/train/{train_no}/schedule")
def schedule(train_no: str):
    if train_no not in SCHEDULE: raise HTTPException(404, "Train not found")
    return sorted(SCHEDULE[train_no], key=lambda r: int(r["seq"]))

@app.get("/train/{train_no}/status")
def status(train_no: str):
    row = latest(train_no)
    now = datetime.now(timezone.utc)
    if row and now - row["fetched_at"].replace(tzinfo=timezone.utc) < FRESH:
        return {**dict(row), "source": "cache"}          # collector keeps this fresh
    try:
        s = provider.get_status(train_no)                 # on-demand fetch, then store
        save_status(s)
        return {**s, "fetched_at": now.isoformat(), "source": "live"}
    except Exception:
        if row: return {**dict(row), "source": "stale"}   # show last known, clearly labelled
        raise HTTPException(503, "No live data available")

@app.get("/train/{train_no}/predict")
def predict(train_no: str):
    s = status(train_no)
    base = avg_delay(train_no) or s["delay_min"]
    # Baseline estimate. Replace with your trained model, and compare MAE against this.
    return {"train_no": train_no, "estimate_delay_min": round(0.6 * s["delay_min"] + 0.4 * base),
            "note": "Estimate, not official railway information"}


@app.get("/api/train/{train_no}/route")
def api_route(train_no: str):
    """Real route, live delay and expected arrival at every halt (RailRadar)."""
    try:
        return railradar.route(train_no)
    except railradar.QuotaExceeded as e:
        raise HTTPException(429, str(e))
    except FileNotFoundError:
        raise HTTPException(404, "No saved sample for this train")
    except requests.HTTPError as e:
        raise HTTPException(502, f"Data provider error {e.response.status_code}")
    except KeyError as e:
        raise HTTPException(500, f"Missing setting or field: {e}")

def _call(fn, *a):
    try: return fn(*a)
    except railradar.QuotaExceeded as e: raise HTTPException(429, str(e))
    except FileNotFoundError: raise HTTPException(404, "Not available in offline sample mode")
    except requests.HTTPError as e:
        code = e.response.status_code
        raise HTTPException(404 if code == 404 else 502, "No trains found" if code == 404 else f"Data provider error {code}")

@app.get("/api/stations")
def api_stations(): return _call(railradar.stations)

@app.get("/api/trains")
def api_trains(): return _call(railradar.train_names)

@app.get("/api/between/{frm}/{to}")
def api_between(frm: str, to: str, date: str | None = None):
    frm, to = frm.upper(), to.upper()
    if not (re.fullmatch(r"[A-Z0-9]{1,10}", frm) and re.fullmatch(r"[A-Z0-9]{1,10}", to)):
        raise HTTPException(400, "Invalid station code")
    if date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date): raise HTTPException(400, "Invalid date")
    return _call(railradar.between, frm, to, date)

# The website: open http://127.0.0.1:8000/
FRONT = os.path.join(os.path.dirname(__file__), "..", "frontend")
if os.path.isdir(FRONT):
    app.mount("/", StaticFiles(directory=FRONT, html=True), name="web")
