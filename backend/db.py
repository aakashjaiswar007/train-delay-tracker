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
