import json
import os
import sys
from pathlib import Path

if sys.platform == "darwin":
    HOME = Path.home() / "Library" / "Application Support" / "sharedframe"
else:
    HOME = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "sharedframe"

CONFIG, STATE, TOKEN, LOG = HOME / "config.json", HOME / "state.json", HOME / "token.txt", HOME / "sharedframe.log"

DEFAULTS = {
    "album": "",
    "tv": "",
    "tv_id": "",
    "slideshow_minutes": 15,
    "check_minutes": 10,
    "matte": "shadowbox_polar",
    "portrait_matte": "shadowbox_polar",
}


def _read(path: Path, default):
    return json.loads(path.read_text()) if path.exists() else default


def _write(path: Path, data) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1))
    os.replace(tmp, path)


def load_config() -> dict:
    return {**DEFAULTS, **_read(CONFIG, {})}


def save_config(cfg: dict) -> None:
    _write(CONFIG, cfg)


def load_state() -> dict:
    return _read(STATE, {})


def save_state(state: dict) -> None:
    _write(STATE, state)
