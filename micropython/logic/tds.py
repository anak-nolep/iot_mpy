# DFROBOT TDS SENSOR (ESP32 ADC1, async median-filtered)
import asyncio
from machine import ADC, Pin

import env
from extra_lib import median


class TDSSensor:
    def __init__(self, pin=None, samples=None, vref=None):
        pin = env.TDS_PIN if pin is None else pin
        self.samples = env.TDS_SAMPLES if samples is None else samples
        self.vref = env.TDS_VREF if vref is None else vref

        self.adc = ADC(Pin(pin))
        self.adc.atten(ADC.ATTN_11DB)
        self.adc.width(ADC.WIDTH_12BIT)

    async def read_voltage(self):
        readings = []
        for _ in range(self.samples):
            readings.append(self.adc.read())
            await asyncio.sleep_ms(10)
        raw = median(readings)
        return raw * self.vref / 4095.0

    async def read_ppm(self, temp_c=None):
        temp_c = env.DEFAULT_TEMP_C if temp_c is None else temp_c
        voltage = await self.read_voltage()
        comp_coeff = 1.0 + 0.02 * (temp_c - 25.0)
        comp_v = voltage / comp_coeff
        tds = (
            133.42 * (comp_v ** 3)
            - 255.86 * (comp_v ** 2)
            + 857.39 * comp_v
        ) * 0.5
        if tds < 0.0:
            tds = 0.0
        return round(tds, 2)
