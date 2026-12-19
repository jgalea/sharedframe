<h1 align="center">sharedframe</h1>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/LICENSE-MIT-5C9E31?style=for-the-badge" alt="License"></a>
  <a href="https://agentvania.com"><img src="https://img.shields.io/badge/BUILT%20BY-AGENTVANIA-8A2BE2?style=for-the-badge" alt="Built by"></a>
</p>

<p align="center"><b>Turn a Samsung The Frame into a family photo frame that anyone can add to from their iPhone.</b></p>

Family members add photos to an iCloud shared album from the Photos share sheet. A computer in the same house as the TV checks the album every few minutes, uploads new photos to Art Mode's My Photos, removes the ones taken out of the album, and keeps the Frame shuffling through them.

The TV only accepts uploads from its own network, so the job runs on a computer that lives there and stays on most of the day: a Mac, a Raspberry Pi, any machine with Python.

## Set up the album

On an iPhone: Photos → select some photos → Share → Add to Shared Album → New Shared Album. Then open the album, tap the people icon, turn on **Public Website** and copy the link. Invite anyone else who should be able to add photos.

Shared albums work with iCloud Photos switched off; only the Shared Albums setting is needed.

## Install on the computer next to the TV

```
curl -LsSf https://astral.sh/uv/install.sh | sh
uv tool install git+https://github.com/jgalea/sharedframe
sharedframe setup "https://www.icloud.com/sharedalbum/#..."
sharedframe sync
sharedframe install
```

`setup` finds the TV on the network and connects to it. The first time, the TV asks whether to allow "sharedframe": press Allow on the remote. `install` adds a background job on macOS that syncs every 10 minutes and updates the tool once a day. On Linux it prints a crontab line instead.

If the Mac sleeps, photos arrive the next time it wakes. To keep it awake while plugged in: `sudo pmset -c sleep 0`.

## Commands

| Command | What it does |
|---|---|
| `sharedframe setup <link> [--tv IP]` | Save the album link and find the TV |
| `sharedframe sync [--dry-run]` | Bring the TV in line with the album |
| `sharedframe status` | Album, TV and how many photos are on it |
| `sharedframe install` / `uninstall` | Start or stop the background jobs |
| `sharedframe remove-all` | Delete every photo sharedframe put on the TV |

sharedframe only ever deletes photos it uploaded itself. Art and photos added on the TV or through SmartThings stay where they are.

Settings live in `~/Library/Application Support/sharedframe/config.json` (`~/.config/sharedframe/` on Linux): `slideshow_minutes`, `check_minutes`, and the `matte` and `portrait_matte` used for each photo.

## How it works

The album is read through the same JSON feed Apple's public album web page uses, following the approach in [homeframe](https://github.com/homeframe/homeframe). Photos go to the TV through [samsung-tv-ws-api](https://github.com/xchwarze/samsung-tv-ws-api). Each photo is uploaded once; `state.json` maps album photos to their IDs on the TV.

Tested on a 2021 The Frame (LS03A).
