# iot_mpy aquaculture asyncio entrypoint
import asyncio
import gc
import logging

import aiorepl
import env
from extra_lib import fs as fs_log
import wifi
from logic.other import HeartbeatLED, Relay, ThermistorSensor, check_and_update
from logic.ph import PHSensor
from logic.supabase import push_reading
from logic.tds import TDSSensor

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("main")

state = {
    "device_id": env.DEVICE_ID,
    "ph": None,
    "tds": None,
    "temp_c": None,
    "relay": False,
}


async def sensor_loop(ph_sensor, tds_sensor, temp_sensor, relay):
    while True:
        try:
            temp_c = await temp_sensor.read_temp_c()
            tds = await tds_sensor.read_ppm(temp_c=temp_c)
            ph = await ph_sensor.read_ph()
            relay_on = relay.auto_control(ph, tds, temp_c)

            state["temp_c"] = temp_c
            state["tds"] = tds
            state["ph"] = ph
            state["relay"] = relay_on

            gc.collect()
            log.info(
                "Sensors -> pH=%s TDS=%sppm T=%sC relay=%s free_mem=%d",
                ph,
                tds,
                temp_c,
                relay_on,
                gc.mem_free() if hasattr(gc, "mem_free") else -1,
            )
        except Exception as exc:
            log.error("Sensor loop error: %s", exc)

        await asyncio.sleep(env.READ_INTERVAL_S)


async def push_loop():
    await asyncio.sleep(5)
    while True:
        try:
            if state["ph"] is not None:
                payload = {
                    "device_id": state["device_id"],
                    "ph": state["ph"],
                    "tds": state["tds"],
                    "temp_c": state["temp_c"],
                    "relay": state["relay"],
                }
                if await wifi.ensure_connected():
                    if push_reading(payload):
                        # Replay at most 2 queued rows per cycle to avoid TLS memory spikes
                        fs_log.flush_readings(push_reading, max_items=2)
                    else:
                        fs_log.queue_reading(payload)
                else:
                    fs_log.queue_reading(payload)
        except Exception as exc:
            log.error("Push loop error: %s", exc)
            fs_log.log_event("ERROR", "push", str(exc))

        await asyncio.sleep(env.PUSH_INTERVAL_S)


async def ota_loop():
    if not getattr(env, "UGIT_AUTO_UPDATE", False):
        log.info("OTA auto-update disabled (UGIT_AUTO_UPDATE=False)")
        return

    interval_days = getattr(env, "UGIT_INTERVAL_DAYS", 1)
    interval_s = max(60, int(interval_days * 86400))
    log.info("OTA auto-update enabled (every %s day(s) / %ss)", interval_days, interval_s)

    await asyncio.sleep(30)
    while True:
        try:
            if await wifi.ensure_connected():
                await check_and_update()
        except Exception as exc:
            log.error("OTA loop error: %s", exc)
            fs_log.log_event("ERROR", "ota", str(exc))

        await asyncio.sleep(interval_s)


async def heartbeat_loop(led):
    interval_s = getattr(env, "LED_BLINK_S", 1.0)
    while True:
        # Dim green when WiFi connected, dim amber when offline
        color = (0, 16, 0) if wifi.is_connected() else (16, 8, 0)
        led.toggle(color=color)
        await asyncio.sleep(interval_s)


async def wifi_watchdog():
    while True:
        try:
            if not wifi.is_connected():
                await wifi.connect()
        except Exception as exc:
            log.error("WiFi watchdog error: %s", exc)

        await asyncio.sleep(30)


async def main():
    log.info(env.welcome)
    fs_log.log_clock("boot", env.welcome)

    led = HeartbeatLED()
    ph_sensor = PHSensor()
    tds_sensor = TDSSensor()
    temp_sensor = ThermistorSensor()
    relay = Relay()

    await wifi.connect()

    repl_task = asyncio.create_task(aiorepl.task(globals()))
    tasks = [
        repl_task,
        asyncio.create_task(heartbeat_loop(led)),
        asyncio.create_task(sensor_loop(ph_sensor, tds_sensor, temp_sensor, relay)),
        asyncio.create_task(push_loop()),
        asyncio.create_task(ota_loop()),
        asyncio.create_task(wifi_watchdog()),
    ]
    await asyncio.gather(*tasks)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Stopped by user")
