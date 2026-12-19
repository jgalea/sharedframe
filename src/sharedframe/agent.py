"""Background jobs on macOS: sync every few minutes, update the tool once a day."""

import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

from . import config

AGENTS = Path.home() / "Library" / "LaunchAgents"
SYNC, UPDATE = "io.github.sharedframe.sync", "io.github.sharedframe.update"
PATH = f"{Path.home()}/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"


def _load(label: str, job: dict) -> None:
    plist = AGENTS / f"{label}.plist"
    subprocess.run(["launchctl", "unload", str(plist)], capture_output=True)
    AGENTS.mkdir(parents=True, exist_ok=True)
    plist.write_bytes(plistlib.dumps({"Label": label, "EnvironmentVariables": {"PATH": PATH}, **job}))
    subprocess.run(["launchctl", "load", str(plist)], check=True)


def install(minutes: int) -> list[str]:
    if sys.platform != "darwin":
        exe = shutil.which("sharedframe") or "sharedframe"
        return [f"Not macOS. Add this to your crontab instead:\n*/{minutes} * * * * {exe} sync"]
    exe = shutil.which("sharedframe") or os.path.abspath(sys.argv[0])
    log = str(config.LOG)
    _load(SYNC, {"ProgramArguments": [exe, "sync"], "StartInterval": minutes * 60, "RunAtLoad": True,
                 "StandardOutPath": log, "StandardErrorPath": log})
    done = [f"sync runs every {minutes} min (log: {log})"]
    if shutil.which("uv"):
        _load(UPDATE, {"ProgramArguments": ["/bin/sh", "-c", "uv tool upgrade sharedframe"],
                       "StartCalendarInterval": {"Hour": 4, "Minute": 30},
                       "StandardOutPath": log, "StandardErrorPath": log})
        done.append("updates itself daily at 04:30")
    return done


def uninstall() -> None:
    for label in (SYNC, UPDATE):
        plist = AGENTS / f"{label}.plist"
        if plist.exists():
            subprocess.run(["launchctl", "unload", str(plist)], capture_output=True)
            plist.unlink()
