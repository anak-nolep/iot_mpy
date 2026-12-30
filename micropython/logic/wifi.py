# Async WiFi helper for ESP32 MicroPython
#too broke to affort webui hotspot setup
import asyncio
import logging
import network
import time

import env

log = logging.getLogger("wifi")

_wlan = network.WLAN(network.STA_IF)


def is_connected():
    return _wlan.active() and _wlan.isconnected()


def status_info():
    if not is_connected():
        return {"connected": False, "ip": None, "rssi": None}
    ip = _wlan.ifconfig()[0]
    try:
        rssi = _wlan.status("rssi")
    except Exception:
        rssi = None
    return {"connected": True, "ip": ip, "rssi": rssi}


async def connect(ssid=None, password=None, timeout_s=None):
    ssid = env.WIFI_SSID if ssid is None else ssid
    password = env.WIFI_PASSWORD if password is None else password
    timeout_s = env.WIFI_TIMEOUT_S if timeout_s is None else timeout_s

    if not ssid:
        log.warning("WIFI_SSID is empty; running offline")
        return False

    if is_connected():
        return True

    _wlan.active(True)
    log.info("Connecting to WiFi: %s", ssid)
    _wlan.connect(ssid, password)

    deadline = time.ticks_add(time.ticks_ms(), int(timeout_s * 1000))
    while not _wlan.isconnected():
        if time.ticks_diff(deadline, time.ticks_ms()) <= 0:
            log.error("WiFi connection timed out after %ss", timeout_s)
            return False
        await asyncio.sleep_ms(250)

    info = status_info()
    log.info("WiFi connected: ip=%s rssi=%s", info["ip"], info["rssi"])
    return True


async def ensure_connected():
    if is_connected():
        return True
    return await connect()
