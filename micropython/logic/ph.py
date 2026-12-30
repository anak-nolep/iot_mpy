# DFROBOT PH SENSOR, with X ohm voltage divider, see env.py
import asyncio
from machine import ADC, Pin

import env
from extra_lib import clamp, median


class PHSensor:
    def __init__(
        self,
        pin=None,
        samples=None,
        vref=None,
        r1=None,
        r2=None,
        slope=None,
        offset=None,
    ):
        pin = env.PH_PIN if pin is None else pin
        self.samples = env.PH_SAMPLES if samples is None else samples
        self.vref = env.PH_VREF if vref is None else vref
        self.r1 = env.PH_VDIV_R1 if r1 is None else r1
        self.r2 = env.PH_VDIV_R2 if r2 is None else r2
        self.slope = env.PH_SLOPE if slope is None else slope
        self.offset = env.PH_OFFSET if offset is None else offset

        self.adc = ADC(Pin(pin))
        self.adc.atten(ADC.ATTN_11DB)
        self.adc.width(ADC.WIDTH_12BIT)

    def _adc_to_sensor_voltage(self, v_adc):
        if self.r1 > 0 and self.r2 > 0:
            return v_adc * (self.r1 + self.r2) / float(self.r2)
        return v_adc

    async def read_voltage(self):
        readings = []
        for _ in range(self.samples):
            readings.append(self.adc.read())
            await asyncio.sleep_ms(10)
        raw = median(readings)
        v_adc = raw * self.vref / 4095.0
        return self._adc_to_sensor_voltage(v_adc)

    async def read_ph(self):
        v_sensor = await self.read_voltage()
        ph = clamp(self.slope * v_sensor + self.offset, 0.0, 14.0)
        return round(ph, 2)
