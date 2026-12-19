# Train Delay Tracker (Unofficial)

Type a train number and get its schedule, live status, and a predicted delay. The project also logs delays automatically, so a real dataset builds up over time and feeds a delay-prediction model and a Power BI dashboard.

> Unofficial project. Not affiliated with Indian Railways. Predicted times are estimates, not official railway information.

## What it does

- **Schedule**: full station-by-station timetable for a train number.
- **Live status**: current delay, last station crossed and next halt, with an on-time check.
- **Delay prediction**: an estimated delay at upcoming stations, from a baseline model and a trained gradient boosting model compared on MAE.
- **Automatic data collection**: a scheduled job logs every tracked train every 15 minutes into a database.
- **Analytics**: aggregates and charts of delay by station, hour and day of week, plus a Power BI dashboard.
- **Web page**: a chat-style interface with a route strip map showing where the train is versus where the timetable says it should be.

## Architecture

```
RailRadar API
     |
     v
collector.py  <--- GitHub Actions (every 15 min)
     |
     v
PostgreSQL (Neon)  <---->  FastAPI (Render)  <---->  Web page (index.html)
     |
     +--> ml/ (training, evaluation)  -->  /predict
     +--> Power BI dashboard
```

## Tech stack

| Layer | Tools |
|---|---|
| Live data | RailRadar API (train live status, schedule, delay endpoints) |
| Backend API | Python, FastAPI, Uvicorn |
| Database | PostgreSQL on Neon (SQLite locally), SQLAlchemy, psycopg |
| Automation | GitHub Actions (scheduled collector) |
| Machine learning | pandas, scikit-learn, LightGBM, joblib |
| Analytics | Power BI, CSV aggregates, matplotlib charts |
| Frontend | HTML, CSS, JavaScript (single page, light and dark theme) |
| Deployment | Render (API), Netlify or Vercel (web page) |

## Project structure

```
.
├── .github/workflows/   # collect.yml: scheduled data collection
├── backend/
│   ├── main.py          # FastAPI app and endpoints
│   ├── db.py            # database table and queries
│   ├── providers.py     # live-data provider, configured by environment variables
│   ├── collector.py     # fetches and stores status for all tracked trains
│   ├── tracked_trains.txt
│   └── requirements.txt
├── data/                # schedule data and sample API responses
├── ml/                  # simulate_data.py, train.py, analysis.py
├── reports/             # metrics.json, aggregates for Power BI, charts
├── tools/               # probe_provider.py: saves a sample provider response
├── frontend/            # web page
├── index.html           # web page entry
└── README.md
```

## API endpoints

| Endpoint | Description |
|---|---|
| `GET /train/{train_no}/schedule` | Ordered timetable for the train |
| `GET /train/{train_no}/status` | Latest delay and last station |
| `GET /train/{train_no}/predict` | Estimated delay with a note that it is an estimate |

Interactive docs are served at `/docs` when the API is running (locally `http://127.0.0.1:8000/docs`, deployed `https://<your-render-app>.onrender.com/docs`).

**How `/status` chooses its data**

1. If the stored status is under 10 minutes old, it is returned with `source: "cache"`.
2. Otherwise a live fetch is made, stored, and returned with `source: "live"`.
3. If the live fetch fails, the last known value is returned with `source: "stale"`. If nothing exists, the API returns 503.

## Getting started

### 1. Clone and install

```bash
git clone https://github.com/aakashjaiswar007/train-delay-tracker.git
cd train-delay-tracker/backend
pip install -r requirements.txt
```

### 2. Configure environment variables

Copy `.env.example` to `.env` and fill it in. Never commit `.env`.

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Database connection string. If unset, a local SQLite file `train.db` is used |
| `PROVIDER` | `http` for a live provider, otherwise demo data is used |
| `PROVIDER_URL` | Live status URL with a `{train_no}` placeholder |
| `PROVIDER_KEY` | API key |
| `PROVIDER_KEY_HEADER` | Header name that carries the key |
| `PROVIDER_FIELDS` | Where the delay and station sit in the response, e.g. `delay=data.delayMinutes,station=data.currentLocation.stationName` |
| `REQUEST_DELAY_SECONDS` | Pause between trains when collecting (default 2) |

To inspect a provider's raw response before mapping fields:

```bash
python tools/probe_provider.py "<PROVIDER_URL>" 12951
```

### 3. Run the API

```bash
uvicorn main:app --reload
```

Open `http://127.0.0.1:8000/docs`.

### 4. Collect data

Add train numbers to `backend/tracked_trains.txt` (one per line), then:

```bash
python collector.py
```

## Automatic collection (GitHub Actions)

`.github/workflows/collect.yml` runs the collector every 15 minutes. Add these repository secrets under Settings, Secrets and variables, Actions:

`DATABASE_URL`, `PROVIDER`, `PROVIDER_URL`, `PROVIDER_KEY`, `PROVIDER_KEY_HEADER`, `PROVIDER_FIELDS`

Add a train number to `tracked_trains.txt` and it is tracked from the next run. History builds up with no manual feeding.

## Machine learning and analytics

Run in this order:

```bash
pip install -r ml/requirements.txt
python ml/simulate_data.py   # synthetic history, for development only
python ml/train.py           # baselines vs gradient boosting, time-based split -> reports/metrics.json
python ml/analysis.py        # CSV aggregates for Power BI + charts in reports/
```

- **Baseline**: `0.6 x current delay + 0.4 x historical average delay` for the train.
- **Model**: gradient boosting trained on logged delays, evaluated with a time-based split and compared with the baseline on MAE.
- **Real data**: once real logs exist, point `train.py` and `analysis.py` at the `status_log` table instead of the synthetic CSV.
- Results from synthetic data are for development only and are never reported as real findings.

| Model | MAE (minutes) |
|---|---|
| Historical-average baseline | _fill in from reports/metrics.json_ |
| Gradient boosting | _fill in from reports/metrics.json_ |

## Power BI dashboard

Built from the aggregates in `reports/` and the `status_log` table. Views include average delay by station, delay by hour of day and day of week, and on-time percentage per train.

_Add a dashboard screenshot here._

## Deployment

- **API**: deployed on Render with root directory `backend`, build command `pip install -r requirements.txt`, and start command `uvicorn main:app --host 0.0.0.0 --port $PORT`. Set the same environment variables as above.
- **Database**: Neon PostgreSQL, shared by the API and the GitHub Actions collector.
- **Web page**: hosted on Netlify or Vercel, calling the Render API.

## Data sources and licences

- Live status and schedule: RailRadar API, used under its terms.
- Open timetable data (optional): data.gov.in and datameet/railways (CC0).
- This project does not scrape NTES or IRCTC.

Credit all data sources and respect their licences.

## Limitations

- Predictions are estimates and can be wrong, especially for long distances or disrupted days.
- Live data depends on the provider's update frequency and availability.
- The model improves only as real logged history grows.

## Author

Aakash Jaiswar
[LinkedIn](https://linkedin.com/in/aakash-jaiswar) | [GitHub](https://github.com/aakashjaiswar007)

## Licence

See the `LICENSE` file.
