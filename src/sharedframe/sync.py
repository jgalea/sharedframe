import fcntl
import io

from PIL import Image, ImageOps

from . import album, config, tv


def prepare(data: bytes) -> bytes:
    """Upright, RGB, no larger than the 4K panel, as JPEG."""
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((3840, 2160), Image.LANCZOS)
        out = io.BytesIO()
        im.save(out, "JPEG", quality=92)
    return out.getvalue()


def resolve_tv(cfg: dict, log) -> str | None:
    """The TV's IP: the saved one if that TV still answers there, else wherever it moved.

    Only the TV paired at setup counts: it is matched on its device id, never on
    being the only Frame around.
    """
    def same_tv(device):
        return bool(device) and device.get("id") == cfg.get("tv_id")

    if any(same_tv(tv.frame_info(cfg["tv"])) for _ in range(2)):
        return cfg["tv"]
    moved = [ip for ip, device in tv.find_frames().items() if same_tv(device)]
    if moved:
        if moved[0] != cfg["tv"]:
            log(f"TV moved to {moved[0]}")
        cfg["tv"] = moved[0]
        config.save_config(cfg)
        return moved[0]
    log("TV not reachable (off, or on another network)")
    return None


def sync(cfg: dict, log=print, dry_run: bool = False) -> None:
    config.HOME.mkdir(parents=True, exist_ok=True)
    with open(config.HOME / "sync.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log("another sync is running")
            return
        _sync(cfg, log, dry_run)


def _sync(cfg: dict, log, dry_run: bool) -> None:
    photos = {p.guid: p for p in album.read_album(cfg["album"])}
    state = config.load_state()

    ip = resolve_tv(cfg, log)
    if not ip:
        return
    art = tv.connect(ip, str(config.TOKEN))
    on_tv = {a["content_id"] for a in art.available(tv.MY_PHOTOS)}

    for guid in [g for g, e in state.items() if e["content_id"] not in on_tv]:
        del state[guid]

    if not photos:
        log("album returned no photos; leaving the TV as it is")
        return

    stale = [g for g, e in state.items() if g not in photos or e["checksum"] != photos[g].checksum]
    new = [g for g in photos if g not in state or g in stale]
    log(f"album {len(photos)}, on TV {len(state)}, to add {len(new)}, to remove {len(stale)}")
    if dry_run:
        return

    for i in range(0, len(stale), 20):
        batch = stale[i : i + 20]
        art.delete_list([state[g]["content_id"] for g in batch])
        for g in batch:
            del state[g]
        config.save_state(state)

    for i, guid in enumerate(new, 1):
        try:
            jpeg = prepare(album.download(photos[guid].url))
        except Exception as e:
            log(f"[{i}/{len(new)}] skipped a photo that couldn't be read: {e}")
            continue
        cid = art.upload(jpeg, matte=cfg["matte"], portrait_matte=cfg["portrait_matte"], file_type="jpg")
        state[guid] = {"content_id": cid, "checksum": photos[guid].checksum}
        config.save_state(state)
        log(f"[{i}/{len(new)}] added {cid}")

    if new or stale:
        tv.set_slideshow(art, cfg["slideshow_minutes"])
        log(f"slideshow: {len(state)} photos, shuffled every {cfg['slideshow_minutes']} min")


def remove_all(cfg: dict, log=print) -> None:
    """Delete every photo sharedframe put on the TV; nothing else is touched."""
    state = config.load_state()
    ip = resolve_tv(cfg, log)
    if not ip or not state:
        return
    art = tv.connect(ip, str(config.TOKEN))
    ids = [e["content_id"] for e in state.values()]
    for i in range(0, len(ids), 20):
        art.delete_list(ids[i : i + 20])
    config.save_state({})
    log(f"removed {len(ids)} photos")
