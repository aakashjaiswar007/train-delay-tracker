from dotenv import load_dotenv
load_dotenv()

import os
from datetime import datetime, timezone
from sqlalchemy import (create_engine, MetaData, Table, Column, Integer, String,
                        DateTime, Float, select, func)

engine = create_engine(os.getenv("DATABASE_URL", "sqlite:///train.db"))
meta = MetaData()

status_log = Table("status_log", meta,
    Column("id", Integer, primary_key=True),
    Column("train_no", String(10), index=True),
    Column("last_station", String(80)),
    Column("delay_min", Float),
    Column("fetched_at", DateTime(timezone=True)),
)

halt_snapshots = Table("halt_snapshots", meta,
    Column("id", Integer, primary_key=True),
    Column("fetched_at", DateTime(timezone=True)),
    Column("train_no", String(10), index=True),
    Column("start_date", String(10)),
    Column("seq", Integer), Column("station_code", String(10)), Column("station", String(80)),
    Column("sched", String(30)), Column("expected", String(30)),
    Column("delay_min", Float), Column("kind", String(12)), Column("delay_now", Float),
)

halt_log = Table("halt_log", meta,
    Column("id", Integer, primary_key=True),
    Column("train_no", String(10), index=True),
    Column("station_code", String(10), index=True),
    Column("station_name", String(80)),
    Column("status", String(20)),
    Column("scheduled_arrival", DateTime(timezone=True)),
    Column("actual_arrival", DateTime(timezone=True)),
    Column("delay_arrival", Float),
    Column("day_of_week", Integer),
    Column("hour", Integer),
    Column("fetched_at", DateTime(timezone=True)),
)

meta.create_all(engine)
def save_status(s: dict):
    with engine.begin() as c:
        c.execute(status_log.insert().values(
            train_no=s["train_no"], last_station=s.get("last_station"),
            delay_min=s.get("delay_min"), fetched_at=datetime.now(timezone.utc)))

def latest(train_no: str):
    with engine.connect() as c:
        return c.execute(select(status_log).where(status_log.c.train_no == train_no)
                         .order_by(status_log.c.fetched_at.desc()).limit(1)).mappings().first()

def avg_delay(train_no: str):
    """Baseline for the ML comparison: historical mean delay for this train."""
    with engine.connect() as c:
        return c.execute(select(func.avg(status_log.c.delay_min))
                         .where(status_log.c.train_no == train_no)).scalar()

def save_snapshot(r: dict, fetched_at):
    """One row per halt. kind='observed' = recorded by the railway, 'predicted' = provider estimate."""
    rows = [dict(fetched_at=fetched_at, train_no=r["train_no"], start_date=r["start_date"], seq=i + 1,
                 station_code=h["code"], station=h["name"], sched=h["sched"], expected=h["expected"],
                 delay_min=h["delay"], kind=h["kind"], delay_now=r["delay_now"]) for i, h in enumerate(r["halts"])]
    with engine.begin() as c:
        c.execute(halt_snapshots.insert(), rows)
    return len(rows)

def last_snapshot_time(train_no: str):
    with engine.connect() as c:
        return c.execute(select(func.max(halt_snapshots.c.fetched_at))
                         .where(halt_snapshots.c.train_no == train_no)).scalar()


def _dt(v):
    return datetime.fromisoformat(v) if v else None

def save_halts(s: dict):
    now = datetime.now(timezone.utc)
    rows = []
    for h in s.get("halts", []):
        sched = _dt(h.get("scheduled_arrival"))
        if sched is None:          # skip the origin station (no arrival time)
            continue
        rows.append(dict(
            train_no=s["train_no"], station_code=h.get("code"),
            station_name=h.get("name"), status=h.get("status"),
            scheduled_arrival=sched, actual_arrival=_dt(h.get("actual_arrival")),
            delay_arrival=h.get("delay_arrival"),
            day_of_week=sched.weekday(), hour=sched.hour, fetched_at=now))
    if rows:
        with engine.begin() as c:
            c.execute(halt_log.insert(), rows)