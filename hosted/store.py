import base64
import hashlib
import os
import shutil
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


COLUMNS = (
    "discord_id, twitch_id, login, token, notifications, drops, paused, "
    "COALESCE((SELECT channel_id FROM channels c WHERE c.discord_id = users.discord_id), 0)"
)


@dataclass
class User:
    discord_id: int
    twitch_id: str
    login: str
    token: str  # None if it can't be decrypted
    notifications: bool
    drops: bool
    paused: bool
    channel: int  # Private channel, 0 if there isn't one


class UserStore:
    """The connected accounts. Twitch tokens are encrypted with ENCRYPTION_SECRET."""

    def __init__(self, data: Path, secret: str):
        self.users_path = data / "users"
        self.users_path.mkdir(parents=True, exist_ok=True)
        os.chmod(data, 0o700)
        key = hashlib.sha256(secret.encode()).digest()
        self.fernet = Fernet(base64.urlsafe_b64encode(key))
        self.lock = threading.Lock()
        self.db = sqlite3.connect(data / "users.db", check_same_thread=False)
        # Overwrite the deleted rows
        self.db.execute("PRAGMA secure_delete = ON")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS users ("
            "discord_id INTEGER PRIMARY KEY, twitch_id TEXT UNIQUE NOT NULL, "
            "login TEXT NOT NULL, token BLOB NOT NULL, "
            "notifications INTEGER NOT NULL DEFAULT 0, "
            "drops INTEGER NOT NULL DEFAULT 0, "
            "paused INTEGER NOT NULL DEFAULT 0, "
            "channel INTEGER NOT NULL DEFAULT 0)"
        )
        # Databases created by the previous versions
        columns = [row[1] for row in self.db.execute("PRAGMA table_info(users)")]
        for column in ("drops", "paused", "channel"):
            if column not in columns:
                self.db.execute(
                    f"ALTER TABLE users ADD COLUMN {column} INTEGER NOT NULL DEFAULT 0"
                )
        # The channels are created before the login: they have their own table
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS channels ("
            "discord_id INTEGER PRIMARY KEY, channel_id INTEGER NOT NULL)"
        )
        self.db.execute(
            "INSERT OR IGNORE INTO channels "
            "SELECT discord_id, channel FROM users WHERE channel != 0"
        )
        self.db.execute("UPDATE users SET channel = 0")
        self.db.commit()

    def __user(self, row):
        try:
            token = self.fernet.decrypt(row[3]).decode()
        except InvalidToken:
            token = None
        return User(row[0], row[1], row[2], token, *map(bool, row[4:7]), row[7])

    def __query(self, sql, *args):
        with self.lock, self.db:
            return self.db.execute(sql, args).fetchall()

    def all(self):
        return [self.__user(row) for row in self.__query(f"SELECT {COLUMNS} FROM users")]

    def get(self, discord_id):
        rows = self.__query(f"SELECT {COLUMNS} FROM users WHERE discord_id = ?", discord_id)
        return self.__user(rows[0]) if rows else None

    def owner_of(self, twitch_id):
        rows = self.__query(
            "SELECT discord_id FROM users WHERE twitch_id = ?", twitch_id
        )
        return rows[0][0] if rows else None

    def save(self, discord_id, twitch_id, login, token):
        self.__query(
            # Drops are on for the new accounts, a new login keeps the choice of the user
            "INSERT INTO users (discord_id, twitch_id, login, token, drops) VALUES (?, ?, ?, ?, 1) "
            "ON CONFLICT (discord_id) DO UPDATE SET twitch_id = excluded.twitch_id, "
            "login = excluded.login, token = excluded.token",
            discord_id, twitch_id, login, self.fernet.encrypt(token.encode()),
        )

    def set_flag(self, discord_id, flag, enabled):
        if flag not in ("notifications", "drops", "paused"):
            raise ValueError(flag)
        self.__query(
            f"UPDATE users SET {flag} = ? WHERE discord_id = ?",
            int(enabled), discord_id,
        )

    def set_channel(self, discord_id, channel_id):
        self.__query(
            "INSERT OR REPLACE INTO channels VALUES (?, ?)", discord_id, channel_id
        )

    def channels(self) -> dict:
        return dict(self.__query("SELECT discord_id, channel_id FROM channels"))

    def channel_of(self, discord_id) -> int:
        return self.channels().get(discord_id, 0)

    def delete(self, discord_id):
        self.__query("DELETE FROM users WHERE discord_id = ?", discord_id)
        self.__query("DELETE FROM channels WHERE discord_id = ?", discord_id)
        shutil.rmtree(self.folder(discord_id), ignore_errors=True)

    def folder(self, discord_id) -> Path:
        return self.users_path / str(int(discord_id))
