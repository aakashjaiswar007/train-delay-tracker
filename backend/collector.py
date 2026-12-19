"""Runs on a schedule. Fetches status for every train in tracked_trains.txt
and stores it, so history builds up automatically. Respects rate limits."""
import os, time, logging
from db import save_status, save_halts
from providers import get_provider

logging.basicConfig(level=logging.INFO)
DELAY = float(os.getenv("REQUEST_DELAY_SECONDS", "2"))   # be polite to the provider

def main(path=os.path.join(os.path.dirname(__file__), "tracked_trains.txt")):
    provider = get_provider()
    trains = [l.strip() for l in open(path) if l.strip() and not l.startswith("#")]
    for no in trains:
        try:
            s = provider.get_status(no)
            if s.get("delay_min") is not None:
                save_status(s)
                save_halts(s)
                logging.info("saved %s delay=%s", no, s["delay_min"])
        except Exception as e:             # one bad train must not stop the run
            logging.warning("failed %s: %s", no, e)
        time.sleep(DELAY)

if __name__ == "__main__":
    main()
