"""Points earned by a user, saved by the miner and read by the bot"""
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

# Bets placed by hand on Twitch are not earnings of the miner
IGNORED_REASONS = {"PREDICTION", "REFUND"}


def stats_path(folder, twitch_id) -> Path:
    return Path(folder) / f"{int(twitch_id)}.stats.db"


def record(path, streamer, reason, points):
    if reason in IGNORED_REASONS or points <= 0:
        return
    with closing(sqlite3.connect(path, timeout=10)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS points ("
            "day TEXT, streamer TEXT, reason TEXT, points INTEGER, "
            "PRIMARY KEY (day, streamer, reason))"
        )
        db.execute(
            "INSERT INTO points VALUES (?, ?, ?, ?) "
            # SQLite before 3.35 needs the columns of the conflict
            "ON CONFLICT (day, streamer, reason) "
            "DO UPDATE SET points = points + excluded.points",
            (date.today().isoformat(), streamer, reason, points),
        )


def summary(path) -> dict:
    """streamers: (name, today, last 7 days, total), sorted by total"""
    result = {"since": None, "streamers": [], "reasons": {}}
    if not Path(path).is_file():
        return result
    today = date.today()
    with closing(sqlite3.connect(path, timeout=10)) as db:
        try:
            result["since"] = db.execute("SELECT MIN(day) FROM points").fetchone()[0]
            result["streamers"] = db.execute(
                "SELECT streamer, SUM(CASE WHEN day = ? THEN points ELSE 0 END), "
                "SUM(CASE WHEN day >= ? THEN points ELSE 0 END), SUM(points) AS total "
                "FROM points GROUP BY streamer ORDER BY total DESC, streamer",
                (today.isoformat(), (today - timedelta(days=6)).isoformat()),
            ).fetchall()
            result["reasons"] = dict(
                db.execute("SELECT reason, SUM(points) FROM points GROUP BY reason")
            )
        except sqlite3.OperationalError:
            pass  # Nothing saved yet
    return result
