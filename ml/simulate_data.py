"""SYNTHETIC delay history for developing the analytics + ML pipeline before real
logs exist. Same shape as real data. Never report results from this as real findings."""
import numpy as np, pandas as pd
rng = np.random.default_rng(42)
ROUTES = {
 "12951": ["Mumbai Central","Borivali","Surat","Vadodara","Kota","New Delhi"],
 "12009": ["Mumbai Central","Surat","Vadodara","Ahmedabad"],
 "11007": ["Mumbai CSMT","Dadar","Kalyan","Lonavala","Pune"],
}
START_HOUR = {"12951": 17, "12009": 6, "11007": 7}
rows = []
for day in pd.date_range("2026-06-01", periods=180):
    fog = 1.0 + (1.2 if day.month in (12, 1) else 0)          # winter fog effect
    weekend = 1.15 if day.dayofweek >= 5 else 1.0
    for no, stops in ROUTES.items():
        d = max(0, rng.normal(2, 3))                           # delay at origin
        for k, st in enumerate(stops):
            hour = (START_HOUR[no] + 2 * k) % 24
            night = 1.4 if (hour >= 20 or hour <= 5) else 1.0
            if k > 0:
                congestion = 2.0 if st in ("Surat", "Kota", "Kalyan") else 0.8
                d = max(0, d + rng.normal(congestion * fog * night * weekend - 1.0, 4))
            rows.append((day, no, k, st, hour, day.dayofweek, day.month, round(d, 1)))
df = pd.DataFrame(rows, columns=["date","train_no","seq","station","hour","dow","month","delay_min"])
df.to_csv("data/synthetic_status_log.csv", index=False)
print(len(df), "rows ->", "data/synthetic_status_log.csv")
