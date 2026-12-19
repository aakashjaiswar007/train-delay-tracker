"""Predict the delay at the DESTINATION from the train's state at an earlier stop.
Compares two simple baselines with gradient boosting, using a time-based split."""
import json, joblib, pandas as pd, numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error as mae

df = pd.read_csv("data/synthetic_status_log.csv", parse_dates=["date"])   # swap for real logs
last = df.groupby(["date","train_no"]).seq.transform("max")
dest = df[df.seq == last][["date","train_no","delay_min"]].rename(columns={"delay_min":"dest_delay"})
x = df[df.seq < last].merge(dest, on=["date","train_no"])
x["stops_left"] = x.groupby("train_no").seq.transform("max") - x.seq
x["train_code"] = x.train_no.astype("category").cat.codes
FEATS = ["train_code","seq","stops_left","delay_min","hour","dow","month"]

cut = x.date.quantile(0.8)                      # train on the past, test on the future
tr, te = x[x.date <= cut], x[x.date > cut]
hist_mean = tr.groupby("train_no").dest_delay.mean()

res = {
 "baseline_historical_mean": mae(te.dest_delay, te.train_no.map(hist_mean)),
 "baseline_persistence":     mae(te.dest_delay, te.delay_min),
}
model = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.06, random_state=0)
model.fit(tr[FEATS], tr.dest_delay)
res["gradient_boosting"] = mae(te.dest_delay, model.predict(te[FEATS]))
res = {k: round(float(v), 2) for k, v in res.items()}
res["train_rows"], res["test_rows"] = len(tr), len(te)
res["data"] = "SYNTHETIC - not a real result"
joblib.dump({"model": model, "feats": FEATS}, "ml/model.joblib")
json.dump(res, open("reports/metrics.json", "w"), indent=2)
print(json.dumps(res, indent=2))
