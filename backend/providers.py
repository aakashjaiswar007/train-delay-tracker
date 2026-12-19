"""Live-data source, configured by environment variables so no code changes are needed.
Only use a source whose terms allow your use. Do NOT scrape NTES/IRCTC.

PROVIDER=http  PROVIDER_URL=https://api.example.com/status/{train_no}
PROVIDER_KEY=...  PROVIDER_KEY_HEADER=X-API-Key
PROVIDER_FIELDS=delay=data.delay_minutes,station=data.last_station
(the dotted paths say where each value sits in the provider's JSON)
"""
import os, requests

def _dig(obj, path):
    for part in path.split("."):
        obj = obj[int(part)] if isinstance(obj, list) else obj.get(part)
        if obj is None: return None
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

def get_provider():
    return HttpProvider() if os.getenv("PROVIDER") == "http" else DemoProvider()
