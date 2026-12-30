# relay, thermistor, update ugit
import asyncio
import gc
import logging
import math
from machine import ADC, Pin

import env
import ugit
from extra_lib import fs, median

log = logging.getLogger("other")


class HeartbeatLED:
    """Simple alive LED for ESP32-S3 (NeoPixel RGB or plain GPIO)."""

    def __init__(self, pin=None, is_neopixel=None):
        pin = getattr(env, "LED_PIN", 48) if pin is None else pin
        self.is_neopixel = getattr(env, "LED_IS_NEOPIXEL", True) if is_neopixel is None else is_neopixel
        self._on = False
        self._np = None
        self._pin = None

        if self.is_neopixel:
            try:
                from neopixel import NeoPixel
                self._np = NeoPixel(Pin(pin, Pin.OUT), 1)
            except Exception as exc:
                log.warning("NeoPixel init failed (%s); falling back to GPIO", exc)
                self.is_neopixel = False

        if not self.is_neopixel:
            self._pin = Pin(pin, Pin.OUT)

        self.off()

    def set(self, enabled, color=(0, 16, 0)):
        self._on = bool(enabled)
        if self._np is not None:
            self._np[0] = color if self._on else (0, 0, 0)
            self._np.write()
        elif self._pin is not None:
            self._pin.value(1 if self._on else 0)

    def off(self):
        self.set(False)

    def toggle(self, color=(0, 16, 0)):
        self.set(not self._on, color=color)


class Relay:
    """Simple active-low or active-high relay controller."""

    def __init__(self, pin=None, active_low=None):
        pin = env.RELAY_PIN if pin is None else pin
        self.active_low = env.RELAY_ACTIVE_LOW if active_low is None else active_low
        self.pin = Pin(pin, Pin.OUT)
        self._state = False
        self.off()

    def set(self, enabled):
        self._state = bool(enabled)
        level = (0 if self._state else 1) if self.active_low else (1 if self._state else 0)
        self.pin.value(level)

    def on(self):
        self.set(True)

    def off(self):
        self.set(False)

    def is_on(self):
        return self._state

    def auto_control(self, ph, tds, temp_c):
        """Turn relay on when water quality drifts outside thresholds."""
        out_of_range = (
            (ph is not None and (ph < env.PH_MIN or ph > env.PH_MAX))
            or (tds is not None and tds > env.TDS_MAX)
            or (temp_c is not None and (temp_c < env.TEMP_MIN or temp_c > env.TEMP_MAX))
        )
        if out_of_range != self._state:
            self.set(out_of_range)
            log.info("Relay auto -> %s (pH=%s, TDS=%s, T=%s)", out_of_range, ph, tds, temp_c)
        return out_of_range


class ThermistorSensor:
    """NTC thermistor temperature sensor using the Beta parameter equation."""

    def __init__(
        self,
        pin=None,
        samples=None,
        vref=None,
        r_ref=None,
        r0=None,
        t0_k=None,
        beta=None,
    ):
        pin = env.THERMISTOR_PIN if pin is None else pin
        self.samples = env.THERMISTOR_SAMPLES if samples is None else samples
        self.vref = env.THERMISTOR_VREF if vref is None else vref
        self.r_ref = env.THERMISTOR_R_REF if r_ref is None else r_ref
        self.r0 = env.THERMISTOR_R0 if r0 is None else r0
        self.t0_k = env.THERMISTOR_T0_K if t0_k is None else t0_k
        self.beta = env.THERMISTOR_BETA if beta is None else beta

        self.adc = ADC(Pin(pin))
        self.adc.atten(ADC.ATTN_11DB)
        self.adc.width(ADC.WIDTH_12BIT)

    async def read_temp_c(self):
        readings = []
        for _ in range(self.samples):
            readings.append(self.adc.read())
            await asyncio.sleep_ms(10)
        raw = median(readings)
        if raw <= 0 or raw >= 4095:
            return env.DEFAULT_TEMP_C

        r_ntc = self.r_ref * (4095.0 / raw - 1.0)
        if r_ntc <= 0:
            return env.DEFAULT_TEMP_C

        inv_t = (1.0 / self.t0_k) + (1.0 / self.beta) * math.log(r_ntc / self.r0)
        temp_c = (1.0 / inv_t) - 273.15
        return round(temp_c, 2)


async def check_and_update():
    """Check GitHub repo via ugit hash-diffing and pull only changed files."""
    if not getattr(env, "UGIT_AUTO_UPDATE", False):
        log.info("ugit: auto update disabled")
        return False

    if not env.GITHUB_USER or not env.GITHUB_REPO:
        log.warning("GITHUB_USER or GITHUB_REPO is empty; skipping OTA check")
        return False

    gc.collect()
    try:
        kwargs = {
            "user": env.GITHUB_USER,
            "repository": env.GITHUB_REPO,
            "branch": env.GITHUB_BRANCH,
            "token": env.GITHUB_TOKEN or "",
            "ignore": env.UGIT_IGNORE,
            "isconnected": True,
        }
        has_updates = ugit.check_for_updates(**kwargs)
        await asyncio.sleep_ms(0)
        if not has_updates:
            log.info("ugit: already up to date")
            return False

        log.info("ugit: updates detected, pulling diff...")
        fs.log_event("INFO", "ugit", "Pulling repository diff update")
        pull_fn = getattr(ugit, "safe_pull_all", ugit.pull_all)
        pull_fn(reset_after=env.UGIT_RESET_AFTER, **kwargs)
        log.info("ugit: update complete")
        fs.log_event("INFO", "ugit", "Update complete")
        return True
    except Exception as exc:
        log.error("ugit update failed: %s", exc)
        fs.log_event("ERROR", "ugit", "Update failed: {}".format(exc))
        return False
    finally:
        gc.collect()
