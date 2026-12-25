"""Run while building the image: checks the imports and the databases"""
import sqlite3
import sys
import tempfile
from pathlib import Path

import hosted.bot  # noqa: F401
import hosted.worker  # noqa: F401
import TwitchChannelPointsMiner  # noqa: F401
from hosted.stats import record, summary
from hosted.store import UserStore

with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / "stats.db"
    record(path, "streamer", "WATCH", 10)
    record(path, "streamer", "WATCH", 10)
    record(path, "streamer", "CLAIM", 50)
    data = summary(path)
    assert data["streamers"] == [("streamer", 70, 70, 70)], data
    assert data["reasons"] == {"WATCH": 20, "CLAIM": 50}, data

    store = UserStore(Path(folder), "x" * 32)
    for login in ("first", "second"):
        store.save(1, "11", login, "token")
    store.set_flag(1, "paused", True)
    store.set_channel(1, 1360000000000000000)
    user = store.get(1)
    assert user.drops, user
    assert (user.login, user.token, user.paused) == ("second", "token", True), user
    assert user.channel == 1360000000000000000 and store.owner_of("11") == 1
    store.delete(1)
    assert store.all() == [] and store.channels() == {}
    store.db.close()

print(f"Self test passed: Python {sys.version.split()[0]}, SQLite {sqlite3.sqlite_version}")
