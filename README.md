# Self-hosted Twitch channel points bot for Discord

Run your own Discord bot that collects Twitch channel points and drops. It works in your server, on your hardware. Everyone you allow connects their own Twitch account and manages their own list of streamers.

> **Automated viewing is against Twitch's rules, and accounts could be suspended.** Use it only if you accept that risk. The bot also warns your users before they connect.

## How it works
1. You post a message with a **Get started** button in a channel of your server.
2. Someone presses it, and the bot creates a private channel for them with the instructions and all the commands. Nobody else is told who pressed it.
3. They use `/login` and approve a code on twitch.tv. The bot never asks for a password.
4. They add their streamers with `/streamer add`. The bot watches them, claims the bonus chests, watch streaks, moments and drops, and joins raids.
5. Their notifications arrive in their channel, without pings.
6. `/logout` stops everything, removes the bot's access to Twitch and deletes their data and channel.

The button and the private channels are optional. Without them, people use the commands directly and get their notifications by DM.

## What you need
- A computer or server that stays on, with [Docker](https://docs.docker.com/get-docker/) and Docker Compose
- A Discord server that you manage

## Setup

### 1. Create your Discord bot
1. Open the [Discord developer portal](https://discord.com/developers/applications) and create an application.
2. On the **Installation** page, set **Install Link** to **None**.
3. On the **Bot** page, turn off **Public Bot** so only you can invite it.
4. On the same page, click **Reset Token** and copy the token. Keep it secret: it gives full control of your bot.

### 2. Prepare your server
1. Create a channel where people start, such as `#twitch`, and a category for the private channels. Both are optional, but recommended.
2. In your Discord settings, turn on **Developer Mode** under **Advanced**. Now you can right-click your server, the channel and the category to copy their IDs.

### 3. Configure
```sh
git clone https://github.com/DefterChain/twitch-miner-discord.git
cd twitch-miner-discord
cp .env.example .env
```
Fill in `.env`:

| Variable | Required | Value |
|---|---|---|
| `DISCORD_BOT_TOKEN` | Yes | Your bot's token |
| `DISCORD_GUILD_ID` | Yes | Your server ID. The bot only works in this server |
| `ENCRYPTION_SECRET` | Yes | At least 32 random characters, for example from `openssl rand -hex 32`. Save a copy: if it changes, everybody has to log in again |
| `DISCORD_CATEGORY_ID` | No | The category for the private channels. Without it, there is no button and notifications are sent by DM |
| `DISCORD_COMMANDS_CHANNEL_ID` | No | The channel where people start. The commands then work only there and in the private channels, except `/admin` |
| `TZ` | No | Your time zone, such as `America/Chicago`, for the logs and the days in `/stats` |
| `MAX_USERS` | No | 10 by default. Twitch recommends at most 10 connections for each IP address, and each user needs one |
| `MAX_STREAMERS` | No | For each user, 15 by default |

### 4. Start it and invite the bot
```sh
docker compose up -d
docker compose logs -f
```
On the first start, the logs show an invite link. Open it and add the bot to your server. The commands appear as soon as it joins.

**On ARM, such as a Raspberry Pi:** the ready-made image is only for Intel and AMD. In `docker-compose.yml`, replace the `image:` line with `build: .`, then run `docker compose up -d --build`.

**With Portainer:** paste `docker-compose.yml` in a new stack, add the variables under **Environment variables**, and replace `./data` with a full path such as `/opt/twitch-miner/data`. Every variable must be in both places: in the `environment:` part of the stack and under **Environment variables**.

### 5. Post the start message
1. Check that the bot can see the start channel and send messages there.
2. Use `/admin panel` in that channel. The bot posts the message with the button.

You only do this once: the button keeps working after restarts and updates.

## Permissions
The bot needs these only for the private channels. If you set `DISCORD_CATEGORY_ID` before inviting it, the invite link already includes them:

- View Channels
- Send Messages
- Read Message History
- Use Application Commands
- Manage Channels

If the bot is already in your server, turn them on for its role in **Server Settings > Roles**. Allowing them only in the category may not be enough.

**Who can use the bot:** go to **Server Settings > Integrations**, select your bot and choose the roles or members. Don't limit the channels there, because it would block the commands in the new private channels: use `DISCORD_COMMANDS_CHANNEL_ID` instead. The button isn't covered by that page, so anyone who can see the start message can press it.

## Commands
Only the person who uses a command can see the reply.

| Command | What it does |
|---|---|
| `/login` | Connect a Twitch account with a code on twitch.tv |
| `/streamer add` | Add a streamer. With `position: top` they go first, also if they are already on the list |
| `/streamer remove` | Stop watching a streamer |
| `/streamer list` | Show the list by priority, who is live and the points |
| `/watching` | Show the streams being watched right now, with the drop progress |
| `/stats` | Show the points earned today, in the last 7 days and in total for each streamer |
| `/drops` | Turn claiming drops on or off. On by default |
| `/notifications` | Turn the notifications on or off: streamers going live or offline, claimed drops and chat mentions |
| `/pause`, `/resume` | Stop for a while without logging out, then start again |
| `/logout` | Stop, remove the bot's access to Twitch, and delete the data and the private channel |

These are only for the host, who is the owner of the bot in the developer portal. If the application belongs to a team, all its members can use them:

| Command | What it does |
|---|---|
| `/admin panel` | Post the start message with the button in the current channel |
| `/admin users` | Show who is connected and if their miner is running |
| `/admin remove` | Disconnect someone and delete their data |

## What gets watched
Twitch counts two streams at a time for channel points. When more streamers are live, the bot chooses in this order:

1. **Watch streaks:** a new stream may be watched first for about 7 minutes to get the bonus
2. **Drops:** streams with drops still to claim, if `/drops` is on
3. **The list,** from the top

The bot checks this all the time, so a streamer at the top of the list takes the place of a lower one when they go live.

- **Drops** move forward on one stream at a time, which is a limit of Twitch. The game account must be linked in the Twitch settings, under **Connections**, and the bot only watches the streamers on the list: it doesn't look for others.
- **Predictions:** the bot never bets points.
- **Chat:** the account joins the chat of the live streamers on the list, but never writes.

## Private channels
- Only that person, the bot and the server's admins can see the channel. They can write and use the commands there.
- Notifications turn on after the first `/login` when the person has a channel. If the bot can't write there, it sends a DM.
- The channel is deleted with `/logout`, with `/admin remove`, or when the person leaves the server.
- If you delete one by hand, the button or `/notifications enabled:True` creates it again. The login and the list are kept.
- Don't clone a private channel: the bot doesn't recognize the copy.

## Your responsibility as the host
- **You hold access to other people's Twitch accounts.** It's encrypted, but whoever has both the `data` folder and `ENCRYPTION_SECRET` can use it. Protect both, and only run the bot for people who trust you.
- **The logs show** the Twitch usernames of your users and the streamers they watch.
- **Accounts are deleted** with `/logout`, with `/admin remove`, or within about an hour after someone leaves your server.

## Data and backup
Everything is in the `data` folder: the accounts and settings in `users.db`, and the lists and points history in `users`. Updating the image doesn't change it.

To back it up, stop the container and copy the folder. Keep `ENCRYPTION_SECRET` in a different place, such as a password manager: without it the logins can't be read.

## Update
```sh
git pull
docker compose pull
docker compose up -d
```
If you use `build: .`, run `docker compose build --pull` instead of `docker compose pull`. With Portainer, update the stack with **Re-pull image** turned on.

After changing `.env`, run `docker compose up -d` again.

## Troubleshooting
| Problem | Fix |
|---|---|
| `Missing environment variable` in the logs | Fill in that variable. With Portainer, check both places |
| `invalid token` in the logs | Reset the token in the developer portal and update the variable |
| `not in the server ... yet` in the logs | Open the invite link next to the message, and check `DISCORD_GUILD_ID` |
| `Private channels: ...` in the logs | Check `DISCORD_CATEGORY_ID` and the [permissions](#permissions). The message says what is missing |
| `Can't decrypt the token` in the logs | `ENCRYPTION_SECRET` changed. Restore it, or use `/login` again |
| `/login` doesn't mention a channel | `DISCORD_CATEGORY_ID` didn't reach the bot |
| A private channel isn't deleted | Turn on **Manage Channels** for the bot's role, then delete that channel by hand |
| New commands don't appear | Restart Discord, or press Ctrl+R |
| `/watching` says that no stream is counted | Wait a couple of minutes after a restart. If it continues, check the logs |

## Credits
Based on [Twitch-Channel-Points-Miner-v2](https://github.com/rdavydov/Twitch-Channel-Points-Miner-v2) 2.0.7 by rdavydov and contributors, modified in December 2026. Not affiliated with Twitch or Discord. Licensed under [GPL-3.0](LICENSE).
