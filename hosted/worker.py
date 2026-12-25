"""The miner of a single user.

The miner keeps its settings in global variables, so every user has a process.
"""
import logging
import os
import threading
import time

from hosted.stats import record, stats_path

logger = logging.getLogger(__name__)


# The watched streams are reported to Twitch every 20 seconds
WATCHING_SECONDS = 120


def watching(miner):
    """The live streamers, and the streams that Twitch is counting right now"""
    live = [s for s in miner.active_streamers() if s.is_online]
    result = []
    for streamer in live:
        stream = streamer.stream
        if time.time() - stream.last_watched > WATCHING_SECONDS:
            continue
        drops = sorted(
            (drop for campaign in stream.campaigns for drop in campaign.drops),
            key=lambda drop: drop.minutes_required - drop.current_minutes_watched,
        )
        result.append(
            {
                "name": streamer.username,
                "title": stream.title or "",
                "game": (stream.game or {}).get("displayName") or "",
                "points": streamer.channel_points,
                "minutes": int(stream.minute_watched),
                "drop": (
                    drops[0].name,
                    drops[0].current_minutes_watched,
                    drops[0].minutes_required,
                )
                if drops
                else None,
            }
        )
    return {"live": len(live), "streams": result}


class Bridge:
    """Receives the commands and sends the notifications through a pipe"""

    # Checked by the logger before sending the notifications
    webhook_api = "pipe"

    def __init__(self, conn):
        self.conn = conn
        self.lock = threading.Lock()

    def post(self, message):
        with self.lock:
            self.conn.send(message)

    # Called by the logger, like the Discord webhook
    def send(self, message, event):
        try:
            self.post(("event", str(event), message))
        except OSError:
            pass

    # Called by the miner when it's ready
    def start(self, miner):
        threading.Thread(
            target=self.__listen, args=(miner,), daemon=True, name="Commands"
        ).start()

    def __listen(self, miner):
        commands = {
            "add": miner.add_streamer,
            "remove": miner.remove_streamer,
            "watching": lambda: watching(miner),
            "list": lambda: [
                (s.username, s.is_online, s.channel_points)
                for s in miner.active_streamers()
            ],
        }
        try:
            self.post(("ready",))
            while True:
                request_id, name, args = self.conn.recv()
                try:
                    result = commands[name](*args)
                except Exception:
                    logger.error("Command failed", exc_info=True)
                    result = None
                self.post(("reply", request_id, result))
        except (EOFError, OSError):
            # The bot is gone
            os._exit(0)


def record_points(streamer_class, path):
    """Save the points when the miner updates its history"""
    update_history = streamer_class.update_history

    def update_and_record(self, reason_code, earned, counter=1):
        update_history(self, reason_code, earned, counter)
        try:
            record(path, self.username, reason_code, earned)
        except Exception:
            logger.error("Can't save the stats", exc_info=True)

    streamer_class.update_history = update_and_record


def main(conn, folder, login, twitch_id, token, claim_drops):
    os.makedirs(folder, exist_ok=True)
    os.chdir(folder)

    from TwitchChannelPointsMiner import TwitchChannelPointsMiner
    from TwitchChannelPointsMiner.classes.Chat import ChatPresence
    from TwitchChannelPointsMiner.classes.entities.Streamer import (
        Streamer,
        StreamerSettings,
    )
    from TwitchChannelPointsMiner.classes.Settings import Priority
    from TwitchChannelPointsMiner.logger import LoggerSettings

    record_points(Streamer, stats_path(folder, twitch_id))
    bridge = Bridge(conn)
    miner = TwitchChannelPointsMiner(
        username=login,
        priority=[Priority.STREAK, Priority.DROPS, Priority.ORDER],
        enable_analytics=False,
        logger_settings=LoggerSettings(
            save=False, less=True, console_username=True, emoji=True, discord=bridge
        ),
        streamer_settings=StreamerSettings(
            make_predictions=False,  # Never bet the points of the users
            follow_raid=True,
            claim_drops=claim_drops,
            claim_moments=True,
            watch_streak=True,
            community_goals=False,
            chat=ChatPresence.ONLINE,
        ),
        discord_bot=bridge,
    )
    miner.twitch.twitch_login.cookies = [
        {"name": "auth-token", "value": token},
        {"name": "persistent", "value": str(twitch_id)},
    ]
    miner.mine([])
