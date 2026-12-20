import socket
import time
import warnings

import requests
from samsungtvws import SamsungTVWS

warnings.filterwarnings("ignore", module="urllib3")

MY_PHOTOS = "MY-C0002"


def frame_info(ip: str) -> dict | None:
    """The TV's device info if `ip` is a Samsung The Frame, else None."""
    try:
        device = requests.get(f"http://{ip}:8001/api/v2/", timeout=4).json()["device"]
    except (requests.RequestException, ValueError, KeyError):
        return None
    return device if str(device.get("FrameTVSupport")).lower() == "true" else None


def find_frames(seconds: float = 6) -> dict[str, dict]:
    """Frame TVs on the local network, as {ip: device info}."""
    from zeroconf import ServiceBrowser, Zeroconf

    zc, names = Zeroconf(), set()

    class Listener:
        def add_service(self, zc, kind, name):
            names.add((kind, name))

        def update_service(self, zc, kind, name):
            names.add((kind, name))

        def remove_service(self, *a):
            pass

    ServiceBrowser(zc, "_samsungmsf._tcp.local.", Listener())
    time.sleep(seconds)
    ips = set()
    for kind, name in names:
        info = zc.get_service_info(kind, name, timeout=3000)
        ips.update(socket.inet_ntoa(a) for a in (info.addresses if info else []) if len(a) == 4)
    zc.close()
    return {ip: d for ip in ips if (d := frame_info(ip))}


def connect(ip: str, token_file: str):
    tv = SamsungTVWS(host=ip, port=8002, token_file=token_file, name="sharedframe", timeout=60)
    return tv.art()


def set_slideshow(art, minutes: int) -> None:
    args = dict(duration=minutes, type=True, category_id=MY_PHOTOS)
    try:
        art.set_slideshow_status(**args)
    except Exception:
        art.set_auto_rotation_status(**args)
