import asyncio
import itertools
import logging
import multiprocessing
import threading
import time

from hosted import worker

logger = logging.getLogger(__name__)
context = multiprocessing.get_context("spawn")

COMMAND_TIMEOUT = 60


class NotReady(Exception):
    pass


class Miner:
    """The process with the miner of a user"""

    def __init__(self, user, folder, loop, on_event):
        self.loop = loop
        self.on_event = on_event
        self.discord_id = user.discord_id
        self.ready = False
        self.started_at = time.monotonic()
        self.replies = {}
        self.ids = itertools.count()
        self.conn, child = context.Pipe()
        self.process = context.Process(
            target=worker.main,
            args=(
                child, str(folder), user.login, user.twitch_id, user.token, user.drops
            ),
            daemon=True,
        )
        self.process.start()
        child.close()
        threading.Thread(target=self.__listen, daemon=True).start()

    def __listen(self):
        try:
            while True:
                message = self.conn.recv()
                self.loop.call_soon_threadsafe(self.__handle, message)
        except (EOFError, OSError, RuntimeError):
            try:
                self.loop.call_soon_threadsafe(self.__closed)
            except RuntimeError:
                pass  # The bot is closing

    def __handle(self, message):
        if message[0] == "ready":
            self.ready = True
        elif message[0] == "reply":
            future = self.replies.pop(message[1], None)
            if future is not None and not future.done():
                future.set_result(message[2])
        elif message[0] == "event":
            self.on_event(self.discord_id, message[1], message[2])

    def __closed(self):
        self.ready = False
        for future in self.replies.values():
            if not future.done():
                future.set_exception(NotReady())
        self.replies.clear()

    async def call(self, name, *args):
        if not self.ready:
            raise NotReady()
        request_id = next(self.ids)
        future = self.replies[request_id] = self.loop.create_future()
        try:
            self.conn.send((request_id, name, args))
            return await asyncio.wait_for(future, COMMAND_TIMEOUT)
        except (OSError, asyncio.TimeoutError):
            raise NotReady() from None
        finally:
            self.replies.pop(request_id, None)

    def stop(self):
        # The list is saved at every change, there is nothing to wait for
        self.process.kill()
        self.process.join(5)
        self.conn.close()


class Manager:
    def __init__(self, store, on_event):
        self.store = store
        self.on_event = on_event
        self.miners = {}

    def start(self, user):
        self.stop(user.discord_id)
        self.miners[user.discord_id] = Miner(
            user,
            self.store.folder(user.discord_id),
            asyncio.get_running_loop(),
            self.on_event,
        )

    def stop(self, discord_id):
        miner = self.miners.pop(discord_id, None)
        if miner is not None:
            miner.stop()

    def stop_all(self):
        for discord_id in list(self.miners):
            self.stop(discord_id)

    def restart_crashed(self):
        for discord_id, miner in list(self.miners.items()):
            # At most one restart every 5 minutes
            if (
                not miner.process.is_alive()
                and time.monotonic() - miner.started_at > 300
            ):
                user = self.store.get(discord_id)
                if user is not None and user.token is not None:
                    logger.warning(f"The miner of {discord_id} stopped, restarting it")
                    self.start(user)

    async def call(self, discord_id, name, *args):
        miner = self.miners.get(discord_id)
        if miner is None:
            raise NotReady()
        return await miner.call(name, *args)
