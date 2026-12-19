"""RailRadar adapter: fetches the REAL live route + delay history and normalises it for our app.
Key comes from the environment or a private .env file (never commit it).
RAILRADAR_SAMPLE_DIR=tools  -> read the saved JSON files instead of calling the API (costs 0 requests)."""
import os, json, time, requests
from datetime import datetime

def load_env(name=".env"):
    p = os.path.join(os.path.dirname(__file__), "..", name)
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.split(" #")[0].strip().strip('"'))
load_env()

BASE = os.getenv("RAILRADAR_BASE", "https://api.railradar.in/v1")
SAMPLE = os.getenv("RAILRADAR_SAMPLE_DIR")
LIMIT = int(os.getenv("MONTHLY_REQUEST_LIMIT", "450"))      # free plan is 500; keep a safety margin
QUOTA = os.path.join(os.path.dirname(__file__), "..", "data", "quota.json")
_cache = {}
DISK_TTL = {"delay": 7 * 86400, "schedule": 30 * 86400, "stations": 30 * 86400, "trainlist": 30 * 86400, "between": 86400}      # slow-changing data is kept on disk

class QuotaExceeded(Exception): pass

def _count():
    month = datetime.now().strftime("%Y-%m")
    try: q = json.load(open(QUOTA))
    except Exception: q = {}
    if q.get("month") != month: q = {"month": month, "used": 0}
    if q["used"] >= LIMIT:
        raise QuotaExceeded(f"Monthly request budget used ({q['used']}/{LIMIT}). Try again next month.")
    q["used"] += 1
    os.makedirs(os.path.dirname(QUOTA), exist_ok=True)
    json.dump(q, open(QUOTA, "w"))

def _get(path, name, train_no, ttl):
    hit = _cache.get((name, train_no))
    if hit and time.time() - hit[0] < ttl: return hit[1]
    disk = os.path.join(os.path.dirname(__file__), "..", "data", f"cache_{name}_{train_no}.json")
    if name in DISK_TTL and not SAMPLE and os.path.exists(disk) and time.time() - os.path.getmtime(disk) < DISK_TTL[name]:
        data = json.load(open(disk, encoding="utf-8"))          # history changes slowly: reuse for 7 days
    elif SAMPLE:
        data = json.load(open(os.path.join(SAMPLE, f"{name}_{train_no}.json"), encoding="utf-8"))["data"]
    else:
        _count()
        key, h = os.environ["PROVIDER_KEY"], os.getenv("PROVIDER_KEY_HEADER", "X-API-Key")
        r = requests.get(BASE + path, headers={h: f"Bearer {key}" if h.lower() == "authorization" else key}, timeout=20)
        r.raise_for_status()
        data = r.json()["data"]
        if name in DISK_TTL:
            os.makedirs(os.path.dirname(disk), exist_ok=True)
            json.dump(data, open(disk, "w", encoding="utf-8"))
    _cache[(name, train_no)] = (time.time(), data)
    return data

def route(train_no):
    live = _get(f"/trains/{train_no}/live", "live", train_no, 600)       # cached 10 min
    try: hist = _get(f"/trains/{train_no}/delay", "delay", train_no, 86400)  # cached 1 day
    except Exception: hist = None
    try: sched = _get(f"/trains/{train_no}", "schedule", train_no, 86400)
    except Exception: sched = None
    path = [[x["station"]["lat"], x["station"]["lng"], x["distance"]] for x in (sched or {}).get("route", [])
            if (x.get("station") or {}).get("lat") is not None] or None
    typical = {r["stationCode"]: r.get("delayArrival") for r in (hist or {}).get("route", [])}
    halts = []
    for x in live["route"]:
        if not x.get("isHalt"): continue
        d = x.get("delayArrival") if x.get("delayArrival") is not None else x.get("delayDeparture")
        halts.append({"code": x["stationCode"], "name": x["stationName"], "km": x.get("distance", 0),
                      "sched": x.get("scheduledArrival") or x.get("scheduledDeparture"),
                      "expected": x.get("actualArrival") or x.get("actualDeparture"),
                      "delay": d, "status": x.get("status"),
                      "kind": x.get("provenance"),           # "observed" = recorded, "predicted" = estimate
                      "typical": typical.get(x["stationCode"])})
    cur, pos = live.get("currentLocation") or {}, None
    if cur.get("distanceFromOriginKm") is not None and len(halts) > 1:
        d, pos = cur["distanceFromOriginKm"], float(len(halts) - 1)
        for i in range(len(halts) - 1):
            a, b = halts[i]["km"], halts[i + 1]["km"]
            if d < b: pos = i + max(0, d - a) / (b - a); break
    s = (hist or {}).get("summary") or {}
    return {"train_no": train_no, "name": live["trainName"], "start_date": live.get("startDate"),
            "from": halts[0]["name"], "to": halts[-1]["name"], "as_of": live.get("lastUpdatedAt"),
            "status": live.get("status"), "delay_now": live.get("delayMinutes"),
            "now": {"station": cur.get("stationName"), "status": cur.get("status")}, "pos": pos,
            "halts": halts, "path": path,
            "history": {"avg_delay": s.get("averageArrivalDelayMinutes"), "punctuality": s.get("punctualityPercentage"),
                        "worst": (s.get("maxDelayStation") or {}).get("stationName")},
            "source": "RailRadar (independent; not affiliated with Indian Railways)"}


# ---- search helpers: find trains without knowing the number ----
def stations():
    """code -> name for every station. One request, then kept 30 days on disk."""
    return _get("/lookup/stations", "stations", "all", 86400)

def train_names():
    """train number -> name. One request, then kept 30 days on disk."""
    return _get("/lookup/trains", "trainlist", "all", 86400)

def _t(o, *keys):
    for k in keys:
        if (o or {}).get(k): return o[k]

def between(frm, to, date=None):
    """Trains running between two station codes (static timetable, 1 request per pair per day)."""
    d = _get(f"/trains/between/{frm}/{to}" + (f"?date={date}" if date else ""),
             "between", f"{frm}_{to}" + (f"_{date}" if date else ""), 3600)
    out = []
    for x in d.get("trains", []):
        t, a, b = x.get("train") or {}, x.get("from") or {}, x.get("to") or {}
        out.append({"number": t.get("number"), "name": t.get("name"), "type": t.get("type"), "days": t.get("runDays"),
                    "dep": _t(a, "departure", "scheduledDeparture", "departureTime", "arrival", "scheduledArrival"),
                    "arr": _t(b, "arrival", "scheduledArrival", "arrivalTime", "departure", "scheduledDeparture")})
    return {"from": d.get("from"), "to": d.get("to"), "count": len(out), "trains": out}
