"""Twitch login with a code: the user approves it on twitch.tv, no password needed"""
import asyncio
import time

import aiohttp

from TwitchChannelPointsMiner.constants import CLIENT_ID, USER_AGENTS

URL = "https://id.twitch.tv/oauth2"
SCOPES = (
    "channel_read chat:read user_blocks_edit "
    "user_blocks_read user_follows_edit user_read"
)
HEADERS = {
    "Accept": "application/json",
    "Client-Id": CLIENT_ID,
    "Origin": "https://android.tv.twitch.tv",
    "Referer": "https://android.tv.twitch.tv/",
    "User-Agent": USER_AGENTS["Android"]["TV"],
}


class LoginError(Exception):
    """The message is shown to the user"""


class TwitchAuth:
    def __init__(self):
        self.session = None

    async def __request(self, method, path, **kwargs):
        if self.session is None:
            self.session = aiohttp.ClientSession(
                headers=HEADERS, timeout=aiohttp.ClientTimeout(total=20)
            )
        async with self.session.request(method, f"{URL}/{path}", **kwargs) as response:
            try:
                data = await response.json(content_type=None)
            except ValueError:
                data = None
            return response.status, data if isinstance(data, dict) else {}

    async def request_code(self) -> dict:
        status, data = await self.__request(
            "POST", "device", data={"client_id": CLIENT_ID, "scopes": SCOPES}
        )
        if status != 200 or "user_code" not in data or "device_code" not in data:
            raise LoginError("Twitch didn't return a login code. Try again later.")
        return data

    async def wait_token(self, code: dict, timeout: float) -> str:
        interval = max(int(code.get("interval", 5)), 1)
        deadline = time.monotonic() + min(timeout, int(code.get("expires_in", 1800)))
        while time.monotonic() < deadline:
            await asyncio.sleep(interval)
            try:
                status, data = await self.__request(
                    "POST",
                    "token",
                    data={
                        "client_id": CLIENT_ID,
                        "device_code": code["device_code"],
                        "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                    },
                )
            except (aiohttp.ClientError, asyncio.TimeoutError):
                continue
            if status == 200 and "access_token" in data:
                return data["access_token"]
            message = str(data.get("message", "")).lower()
            if "slow_down" in message:
                interval += 5
            elif "invalid device code" in message or "denied" in message:
                break
        raise LoginError("The code expired. Use `/login` to get a new one.")

    async def validate(self, token: str):
        """Returns the account of the token, None if Twitch says it's not valid"""
        status, data = await self.__request(
            "GET", "validate", headers={"Authorization": f"OAuth {token}"}
        )
        if status == 401:
            return None
        if status != 200 or not data.get("login") or not data.get("user_id"):
            raise LoginError("Twitch is not answering. Try again later.")
        return data

    async def revoke(self, token: str) -> bool:
        try:
            status, _ = await self.__request(
                "POST", "revoke", data={"client_id": CLIENT_ID, "token": token}
            )
            # 400: it was already invalid
            return status in (200, 400)
        except (aiohttp.ClientError, asyncio.TimeoutError):
            return False

    async def close(self):
        if self.session is not None:
            await self.session.close()
