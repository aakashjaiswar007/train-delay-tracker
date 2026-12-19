"""Aggregates for the dashboard (CSV for Power BI) and quick charts."""
import pandas as pd, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
df = pd.read_csv("data/synthetic_status_log.csv", parse_dates=["date"])
tables = {
 "delay_by_station": df.groupby(["train_no","seq","station"]).delay_min.mean().round(1).reset_index(),
 "delay_by_hour":    df.groupby("hour").delay_min.mean().round(1).reset_index(),
 "delay_by_weekday": df.groupby("dow").delay_min.mean().round(1).reset_index(),
 "delay_by_month":   df.groupby("month").delay_min.mean().round(1).reset_index(),
}
for n, t in tables.items(): t.to_csv(f"reports/{n}.csv", index=False)
fig, ax = plt.subplots(1, 3, figsize=(13, 3.6))
for a, (n, c) in zip(ax, [("delay_by_hour","hour"),("delay_by_weekday","dow"),("delay_by_month","month")]):
    a.bar(tables[n][c].astype(str), tables[n].delay_min, color="#0f2557"); a.set_title(n.replace("_"," ")); a.set_ylabel("avg delay (min)")
fig.suptitle("Average delay patterns (synthetic demo data)"); fig.tight_layout(); fig.savefig("reports/delay_patterns.png", dpi=140)
print("saved reports/")
