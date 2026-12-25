import os
import sys
from pathlib import Path


def _required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"Missing environment variable: {name}")
    return value


def _number(name, default=None):
    value = os.environ.get(name, "").strip() if default is not None else _required(name)
    try:
        return int(value or default)
    except ValueError:
        sys.exit(f"{name} must be a number")


class Config:
    def __init__(self):
        self.bot_token = _required("DISCORD_BOT_TOKEN")
        self.guild_id = _number("DISCORD_GUILD_ID")
        # Optional: where to create a private channel for each user
        self.category_id = _number("DISCORD_CATEGORY_ID", 0)
        # Optional: the only channel for the commands, with the private ones
        self.commands_channel_id = _number("DISCORD_COMMANDS_CHANNEL_ID", 0)
        self.secret = _required("ENCRYPTION_SECRET")
        if len(self.secret) < 32:
            sys.exit("ENCRYPTION_SECRET must be at least 32 characters long")
        # Twitch recommends at most 10 PubSub connections for each IP address.
        # Up to 16 streamers need a single connection for each user.
        self.max_users = _number("MAX_USERS", 10)
        self.max_streamers = _number("MAX_STREAMERS", 15)
        self.data = Path(os.environ.get("DATA_PATH") or "data").absolute()
