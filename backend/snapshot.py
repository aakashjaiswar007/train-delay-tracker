"""Saves a snapshot of every tracked train's route (all halts) into the database.
Budget rules: at most one snapshot per train every MIN_GAP_HOURS (default 3), and it stops
when the monthly request budget is used up. FORCE=1 ignores the gap (for testing).
Run:  cd backend && python snapshot.py"""
import os, time, logging
from datetime import datetime, timezone, timedelta
import railradar
from db import save_snapshot, last_snapshot_time

logging.basicConfig(level=logging.INFO)
MIN_GAP = float(os.getenv("MIN_GAP_HOURS", "3"))
FORCE = os.getenv("FORCE") == "1"
DELAY = float(os.getenv("REQUEST_DELAY_SECONDS", "2"))

def main(path=os.path.join(os.path.dirname(__file__), "tracked_trains.txt")):
    trains = [l.strip() for l in open(path) if l.strip() and not l.startswith("#")]
    for no in trains:
        now, last = datetime.now(timezone.utc), last_snapshot_time(no)
        if last is not None and not FORCE:
            if last.tzinfo is None: last = last.replace(tzinfo=timezone.utc)
            if now - last < timedelta(hours=MIN_GAP):
                logging.info("skip %s: last snapshot %s is under %sh old", no, last.isoformat(timespec="minutes"), MIN_GAP)
                continue
        try:
            n = save_snapshot(railradar.route(no), now)
            logging.info("saved %s: %d halts", no, n)
        except railradar.QuotaExceeded as e:
            logging.warning("%s", e); break
        except Exception as e:
            logging.warning("failed %s: %s", no, e)
        time.sleep(DELAY)

if __name__ == "__main__":
    main()
