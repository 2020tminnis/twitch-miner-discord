import json
import logging
import os

logger = logging.getLogger(__name__)


class StreamerStore(object):
    """Remembers the changes made at runtime to the streamer list of run.py.

    top:     streamers to place before the ones in run.py, highest priority first
    bottom:  streamers to place after the ones in run.py
    removed: streamers of run.py (or followers) that must be skipped
    """

    __slots__ = ["path", "top", "bottom", "removed"]

    def __init__(self, path: str):
        self.path = path
        self.top = []
        self.bottom = []
        self.removed = []
        self.__load()

    def __load(self):
        if not os.path.isfile(self.path):
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for key in ["top", "bottom", "removed"]:
                setattr(self, key, [str(name).lower() for name in data.get(key, [])])
        except (OSError, ValueError, AttributeError, TypeError) as e:
            self.top, self.bottom, self.removed = [], [], []
            logger.error(f"Can't read {self.path}, ignoring it: {e}")
            try:
                # Keep a copy, the next change would overwrite the file
                os.replace(self.path, f"{self.path}.corrupt")
            except OSError:
                pass

    def __save(self):
        temp_path = f"{self.path}.temp"
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(
                {"top": self.top, "bottom": self.bottom, "removed": self.removed},
                f,
                indent=4,
            )
        os.replace(temp_path, self.path)

    def __forget(self, username):
        for names in [self.top, self.bottom, self.removed]:
            if username in names:
                names.remove(username)

    def apply(self, usernames: list) -> list:
        """Returns the usernames of run.py merged with the saved changes"""
        changed = {*self.top, *self.bottom, *self.removed}
        return self.top + [n for n in usernames if n not in changed] + self.bottom

    def add(self, username: str, top: bool = False):
        self.__forget(username)
        if top is True:
            self.top.insert(0, username)
        else:
            self.bottom.append(username)
        self.__save()

    def remove(self, username: str, configured: bool):
        self.__forget(username)
        if configured is True:
            self.removed.append(username)
        self.__save()
