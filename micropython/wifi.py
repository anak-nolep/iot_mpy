# Async WiFi helper for ESP32 MicroPython with fallback network list
import asyncio
import logging
import network
import time

import env
from extra_lib import fs

log = logging.getLogger("wifi")

_wlan = network.WLAN(network.STA_IF)


def is_connected():
    return _wlan.active() and _wlan.isconnected()


def status_info():
    if not is_connected():
        return {"connected": False, "ip": None, "rssi": None, "ssid": None}
    ip = _wlan.ifconfig()[0]
    try:
        rssi = _wlan.status("rssi")
    except Exception:
        rssi = None
    try:
        ssid = _wlan.config("essid")
    except Exception:
        ssid = None
    return {"connected": True, "ip": ip, "rssi": rssi, "ssid": ssid}


async def _try_connect(ssid, password, timeout_s):
    _wlan.active(True)
    log.info("Trying WiFi: %s", ssid)
    _wlan.connect(ssid, password)

    deadline = time.ticks_add(time.ticks_ms(), int(timeout_s * 1000))
    while not _wlan.isconnected():
        if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
            log.warning("WiFi timeout for %s (%ss)", ssid, timeout_s)
            try:
                _wlan.disconnect()
            except Exception:
                pass
            return False
        await asyncio.sleep_ms(250)

    info = status_info()
    msg = "WiFi connected: ssid={} ip={} rssi={}".format(ssid, info["ip"], info["rssi"])
    log.info("%s", msg)
    fs.log_event("INFO", "wifi", msg)
    return True


async def connect(wifi_list=None, timeout_s=None):
    """Try each (ssid, password) pair in wifi_list until one connects."""
    wifi_list = env.WIFI_LIST if wifi_list is None else wifi_list
    timeout_s = env.WIFI_TIMEOUT_S if timeout_s is None else timeout_s

    if is_connected():
        return True

    if not wifi_list:
        log.warning("WIFI_LIST is empty; running offline")
        fs.log_event("WARN", "wifi", "WIFI_LIST empty; running offline")
        return False

    for entry in wifi_list:
        if not entry or not entry[0]:
            continue
        ssid = entry[0]
        password = entry[1] if len(entry) > 1 else ""
        if await _try_connect(ssid, password, timeout_s):
            return True

    log.error("All WiFi networks in WIFI_LIST failed")
    fs.log_event("ERROR", "wifi", "All fallback WiFi networks failed")
    return False


async def ensure_connected():
    if is_connected():
        return True
    return await connect()
