import argparse
import sys
import time

from . import __version__, agent, album, config, sync, tv


def log(msg: str) -> None:
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}", flush=True)


def cmd_setup(a) -> None:
    cfg = config.load_config()
    cfg["album"] = a.album
    count = len(album.read_album(a.album))
    print(f"Album OK: {count} photos")
    if a.tv:
        cfg["tv"] = a.tv
    else:
        print("Looking for the TV...")
        frames = tv.find_frames()
        if len(frames) != 1:
            names = {ip: d.get("name") for ip, d in frames.items()}
            sys.exit("No Frame TV found on this network." if not frames
                     else f"Several Frame TVs found, pick one with --tv: {names}")
        cfg["tv"] = next(iter(frames))
    info = tv.frame_info(cfg["tv"])
    if not info:
        sys.exit(f"No Samsung The Frame answering at {cfg['tv']}")
    cfg["tv_id"] = info.get("id")
    print(f"TV: {info.get('name')} at {cfg['tv']}")
    print("Connecting. If the TV asks to allow 'sharedframe', press Allow on the remote.")
    tv.connect(cfg["tv"], str(config.TOKEN)).get_artmode()
    for key in ("slideshow_minutes", "check_minutes"):
        if getattr(a, key) is not None:
            cfg[key] = getattr(a, key)
    config.save_config(cfg)
    print(f"Saved to {config.CONFIG}. Next: `sharedframe sync`, then `sharedframe install`.")


def cmd_status(a) -> None:
    cfg, state = config.load_config(), config.load_state()
    print(f"album: {cfg['album'] or '(not set)'}")
    print(f"photos on TV from the album: {len(state)}")
    info = cfg["tv"] and tv.frame_info(cfg["tv"])
    print(f"TV: {info.get('name')} at {cfg['tv']}, power {info.get('PowerState')}" if info
          else f"TV: not reachable at {cfg['tv'] or '(not set)'}")


def main() -> None:
    p = argparse.ArgumentParser(prog="sharedframe", description="Keep a Samsung The Frame in sync with an iCloud shared album.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("setup", help="save the album link and find the TV")
    s.add_argument("album", help="the album's Public Website link")
    s.add_argument("--tv", help="TV IP address (found automatically if left out)")
    s.add_argument("--slideshow-minutes", dest="slideshow_minutes", type=_minutes)
    s.add_argument("--check-minutes", dest="check_minutes", type=_minutes)
    s.set_defaults(func=cmd_setup)

    s = sub.add_parser("sync", help="bring the TV in line with the album")
    s.add_argument("--dry-run", action="store_true", help="show what would change")
    s.set_defaults(func=lambda a: sync.sync(_ready(), log, a.dry_run))

    sub.add_parser("status", help="album, TV and photo count").set_defaults(func=cmd_status)
    sub.add_parser("install", help="run sync in the background (macOS)").set_defaults(
        func=lambda a: [print(line) for line in agent.install(_ready()["check_minutes"])])
    sub.add_parser("uninstall", help="stop the background jobs").set_defaults(func=lambda a: agent.uninstall())
    sub.add_parser("remove-all", help="delete every photo sharedframe added to the TV").set_defaults(
        func=lambda a: sync.remove_all(_ready(), log))

    a = p.parse_args()
    try:
        a.func(a)
    except album.AlbumError as e:
        sys.exit(str(e))


def _minutes(value: str) -> int:
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("must be 1 or more")
    return n


def _ready() -> dict:
    cfg = config.load_config()
    if not cfg["album"]:
        sys.exit("Run `sharedframe setup <album link>` first.")
    return cfg
