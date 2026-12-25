import asyncio
import logging
import signal
import sys


async def run(config):
    import discord

    from hosted.bot import HostedBot

    async with HostedBot(config) as bot:
        # Docker stops the container with SIGTERM
        loop = asyncio.get_running_loop()
        for sign in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sign, lambda: loop.create_task(bot.close()))
        try:
            await bot.start(config.bot_token)
        except discord.LoginFailure:
            sys.exit("Discord bot: invalid token, check DISCORD_BOT_TOKEN")


if __name__ == "__main__":
    from hosted.config import Config

    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
    )
    logging.getLogger("discord").setLevel(logging.WARNING)
    logging.getLogger("discord.client").setLevel(logging.ERROR)
    asyncio.run(run(Config()))
