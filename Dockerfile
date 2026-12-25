# The official image plus the hosted Discord bot
FROM rdavidoff/twitch-channel-points-miner-v2:latest
RUN pip install --no-cache-dir "discord.py>=2.4,<3" "cryptography>=41"
COPY ./TwitchChannelPointsMiner ./TwitchChannelPointsMiner
COPY ./hosted ./hosted
ENV PYTHONUNBUFFERED=1
# Fail the build if something doesn't work with the versions of this image
RUN python -m hosted.selftest
ENTRYPOINT [ "python", "-m", "hosted" ]
