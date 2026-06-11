from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator


DB_PATH = Path("data/tra_tracker.sqlite3")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connect(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connect() as conn:
        conn.executescript(
            """
            create table if not exists watches (
              id integer primary key autoincrement,
              name text not null,
              date text not null,
              from_station text not null,
              to_station text not null,
              time_type text not null default 'departure',
              start_time text not null,
              end_time text not null,
              interval_seconds integer not null default 120,
              notify_enabled integer not null default 1,
              notify_policy text not null default 'any_change',
              status text not null default 'idle',
              last_checked_at text,
              last_changed_at text,
              last_error text,
              created_at text not null,
              updated_at text not null
            );

            create table if not exists train_status_snapshots (
              id integer primary key autoincrement,
              watch_id integer not null references watches(id),
              checked_at text not null,
              raw_result_json text not null,
              created_at text not null
            );

            create table if not exists notification_logs (
              id integer primary key autoincrement,
              watch_id integer not null references watches(id),
              event_type text not null,
              message text not null,
              sent_at text,
              success integer not null default 0,
              error_message text
            );
            """
        )


def list_watches() -> list[sqlite3.Row]:
    with connect() as conn:
        return list(conn.execute("select * from watches order by updated_at desc"))


def get_watch(watch_id: int) -> sqlite3.Row | None:
    with connect() as conn:
        return conn.execute("select * from watches where id = ?", (watch_id,)).fetchone()


def create_watch(data: dict[str, str]) -> int:
    now = utc_now()
    with connect() as conn:
        cursor = conn.execute(
            """
            insert into watches (
              name, date, from_station, to_station, time_type, start_time, end_time,
              interval_seconds, notify_enabled, notify_policy, created_at, updated_at
            ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["name"],
                data["date"],
                data["from_station"],
                data["to_station"],
                data.get("time_type", "departure"),
                data["start_time"],
                data["end_time"],
                int(data.get("interval_seconds", 120)),
                1 if data.get("notify_enabled") else 0,
                data.get("notify_policy", "any_change"),
                now,
                now,
            ),
        )
        return int(cursor.lastrowid)


def update_watch(watch_id: int, data: dict[str, str]) -> None:
    now = utc_now()
    with connect() as conn:
        conn.execute(
            """
            update watches set
              name = ?, date = ?, from_station = ?, to_station = ?, time_type = ?,
              start_time = ?, end_time = ?, interval_seconds = ?,
              notify_enabled = ?, notify_policy = ?, updated_at = ?
            where id = ?
            """,
            (
                data["name"],
                data["date"],
                data["from_station"],
                data["to_station"],
                data.get("time_type", "departure"),
                data["start_time"],
                data["end_time"],
                int(data.get("interval_seconds", 120)),
                1 if data.get("notify_enabled") else 0,
                data.get("notify_policy", "any_change"),
                now,
                watch_id,
            ),
        )


def delete_watch(watch_id: int) -> None:
    with connect() as conn:
        conn.execute("delete from notification_logs where watch_id = ?", (watch_id,))
        conn.execute("delete from train_status_snapshots where watch_id = ?", (watch_id,))
        conn.execute("delete from watches where id = ?", (watch_id,))


def set_watch_status(watch_id: int, status: str, error: str | None = None) -> None:
    with connect() as conn:
        conn.execute(
            """
            update watches
            set status = ?, last_error = ?, updated_at = ?
            where id = ?
            """,
            (status, error, utc_now(), watch_id),
        )


def save_snapshot(watch_id: int, rows: list[dict[str, str]]) -> None:
    now = utc_now()
    with connect() as conn:
        conn.execute(
            """
            insert into train_status_snapshots
              (watch_id, checked_at, raw_result_json, created_at)
            values (?, ?, ?, ?)
            """,
            (watch_id, now, json.dumps(rows, ensure_ascii=False), now),
        )
        conn.execute(
            """
            update watches
            set last_checked_at = ?, updated_at = ?, last_error = null
            where id = ?
            """,
            (now, now, watch_id),
        )


def latest_snapshot_summary(watch_id: int) -> dict[str, object] | None:
    """Compact info about the most recent snapshot for dashboard preview."""
    with connect() as conn:
        row = conn.execute(
            """
            select checked_at, raw_result_json from train_status_snapshots
            where watch_id = ?
            order by checked_at desc
            limit 1
            """,
            (watch_id,),
        ).fetchone()
    if row is None:
        return None
    rows = json.loads(row["raw_result_json"])
    return {
        "checked_at": row["checked_at"],
        "row_count": len(rows),
        "rows": rows,
    }


def latest_snapshot_rows(watch_id: int) -> list[dict[str, str]]:
    with connect() as conn:
        row = conn.execute(
            """
            select raw_result_json from train_status_snapshots
            where watch_id = ?
            order by checked_at desc
            limit 1
            """,
            (watch_id,),
        ).fetchone()
    if row is None:
        return []
    return json.loads(row["raw_result_json"])


def list_snapshots(watch_id: int, limit: int = 20) -> list[sqlite3.Row]:
    with connect() as conn:
        return list(
            conn.execute(
                """
                select * from train_status_snapshots
                where watch_id = ?
                order by checked_at desc
                limit ?
                """,
                (watch_id, limit),
            )
        )
