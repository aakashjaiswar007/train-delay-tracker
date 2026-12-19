# Train chatbot (unofficial)
Type a train number, get schedule, live status, and a predicted delay.

## Run the API
    cd backend && pip install -r requirements.txt
    uvicorn main:app --reload
Docs at http://127.0.0.1:8000/docs

## Next steps
1. Download an open schedule dataset (data.gov.in or datameet/railways, CC0) into backend/data/schedule.csv.
2. Add a permitted live-status provider in providers.py.
3. Log status every 10-15 min (Lambda/Cloud Functions) into S3/BigQuery.
4. Train a delay model (baseline vs LightGBM, report MAE) and load it in /predict.
5. Build the Power BI dashboard from the logged table.
6. Deploy API on Cloud Run/App Runner; host the web page on Vercel/Netlify.

Disclaimer: unofficial project, not affiliated with Indian Railways. Credit data sources and respect their licences.

## Automatic data collection (no manual feeding)
- `backend/tracked_trains.txt` lists the trains to follow. Add a number, and it is tracked from the next run.
- `backend/collector.py` fetches each train's status and stores it in the database (`status_log`).
- `.github/workflows/collect.yml` runs the collector every 15 minutes. Set these repository secrets:
  `DATABASE_URL` (a free hosted Postgres works), `PROVIDER_URL`, `PROVIDER_KEY`, `PROVIDER_KEY_HEADER`, `PROVIDER_FIELDS`.
- The API serves the freshest stored status (under 10 min old), otherwise fetches live, stores it, and falls back to the last known value labelled "stale".
- `/predict` currently uses a historical-average baseline from your own logs. Train a model and compare its MAE against this baseline.
- Private repos have monthly Actions minute limits (check current limits). Use a public repo or a longer interval if needed.

Run locally: `cd backend && pip install -r requirements.txt && python collector.py && uvicorn main:app --reload`

## Analytics + ML (run in this order)
    pip install -r ml/requirements.txt
    python ml/simulate_data.py   # synthetic history, for development only
    python ml/train.py           # baselines vs gradient boosting, time-based split -> reports/metrics.json
    python ml/analysis.py        # CSV aggregates for Power BI + charts in reports/
When real logs exist, point `train.py` and `analysis.py` at the `status_log` table instead of the synthetic CSV.
Never publish results from synthetic data as real findings.

## Snowflake (analytics warehouse)
Operational store (Postgres/SQLite) takes the frequent writes. Snowflake is the analytics layer:
    pip install -r warehouse/requirements.txt
    python warehouse/load_to_snowflake.py synthetic   # practise with demo data
    python warehouse/load_to_snowflake.py live        # real logs, once collected
Run `warehouse/analytics.sql` in Snowflake to create the views, then connect Power BI to them.
Snowflake offers a 30-day free trial; check current terms and watch credit usage (set a resource monitor, suspend the warehouse when idle).

## Free stack (no paid accounts)
| Role | Free choice used | Paid/trial alternative (optional, later) |
|---|---|---|
| Scheduler / orchestration | GitHub Actions (`collect_free.yml`) | Azure Functions / Data Factory |
| Raw storage | CSV on a `data` branch of this repo | Azure Blob Storage |
| Transform | `etl/transform.py` (pandas, Parquet) | same |
| Warehouse + SQL | DuckDB (`etl/load_duckdb.py`) | Snowflake (`warehouse/`) |
| Dashboard | Power BI reading `reports/v_*.csv` | Power BI on Snowflake |

Run the whole ETL on demo data:
    pip install -r etl/requirements.txt
    python etl/run_all.py demo
After real data is collected: `python etl/run_all.py live`.
The Snowflake and Azure parts are kept as optional add-ons and are not needed to run the project.

## Real data (RailRadar)
`backend/railradar.py` reads the real live route and delay history. Put your key in a private `.env` file (see `.env.example`); it is git-ignored.
Run the site: `cd backend && uvicorn main:app --reload`, then open http://127.0.0.1:8000/.
Free-plan budget: responses are cached (live 10 min, history 1 day) and `data/quota.json` counts requests against `MONTHLY_REQUEST_LIMIT`.
Development without spending requests: set `RAILRADAR_SAMPLE_DIR=tools` to read saved JSON files.
Times marked "estimate" are the provider's predictions; "recorded" times were actually observed.
