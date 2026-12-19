"""Live-data source, configured by environment variables.
Only use a source whose terms allow your use. Do NOT scrape NTES/IRCTC.

PROVIDER=railradar
PROVIDER_URL=<live status URL with {train_no} in it>
PROVIDER_KEY=<your key>
PROVIDER_KEY_HEADER=<header name RailRadar expects>
"""
import os, requests
from dotenv import load_dotenv

load_dotenv()  # reads the .env file


def _dig(obj, path):
    for part in path.split("."):
        obj = obj[int(part)] if isinstance(obj, list) else obj.get(part)
        if obj is None:
            return None
    return obj


class DemoProvider:
    def get_status(self, train_no):
        return {"train_no": train_no, "last_station": "Vadodara", "delay_min": 18}


class HttpProvider:
    def __init__(self):
        self.url = os.environ["PROVIDER_URL"]
        self.headers = {}
        if os.getenv("PROVIDER_KEY"):
            self.headers[os.getenv("PROVIDER_KEY_HEADER", "X-API-Key")] = os.environ["PROVIDER_KEY"]
        self.fields = dict(p.split("=") for p in os.environ["PROVIDER_FIELDS"].split(","))

    def get_status(self, train_no):
        r = requests.get(self.url.format(train_no=train_no), headers=self.headers, timeout=15)
        r.raise_for_status()
        j = r.json()
        return {"train_no": train_no,
                "last_station": _dig(j, self.fields["station"]),
                "delay_min": _dig(j, self.fields["delay"])}


class RailRadarProvider:
    def __init__(self):
        self.url = os.environ["PROVIDER_URL"]
        key = os.environ["PROVIDER_KEY"]
        header = os.getenv("PROVIDER_KEY_HEADER", "X-API-Key")
        # Some APIs want "Authorization: Bearer <key>", others want the raw key
        self.headers = {header: f"Bearer {key}" if header.lower() == "authorization" else key}

    def get_status(self, train_no):
        r = requests.get(self.url.format(train_no=train_no), headers=self.headers, timeout=15)
        r.raise_for_status()
        d = r.json().get("data") or {}

        loc = d.get("currentLocation") or {}
        nxt = d.get("nextHalt") or {}

        # Every real halt (stop) with scheduled vs predicted/actual arrival
        halts = []
        for s in d.get("route", []):
            if s.get("isHalt"):
                halts.append({
                    "code": s.get("stationCode"),
                    "name": s.get("stationName"),
                    "status": s.get("status"),
                    "scheduled_arrival": s.get("scheduledArrival"),
                    "actual_arrival": s.get("actualArrival"),
                    "delay_arrival": s.get("delayArrival"),
                    "platform": s.get("platform"),
                })

        return {
            "train_no": train_no,
            "train_name": d.get("trainName"),
            "running_status": d.get("status"),
            "last_station": loc.get("stationName"),
            "next_station": nxt.get("stationName"),
            "delay_min": d.get("delayMinutes"),
            "halts": halts,
        }


def get_provider():
    p = os.getenv("PROVIDER")
    if p == "railradar":
        return RailRadarProvider()
    if p == "http":
        return HttpProvider()
    return DemoProvider()