# ENV SUPABASE, WIFI, GITHUB (ugit), DAN PINS
# Copy/fill values in micropython/env.py (gitignored)

# --- WIFI (fallback list tried in order) ---
WIFI_LIST = [
    # ("primary_ssid", "primary_password"),
    # ("backup_ssid", "backup_password"),
]
WIFI_TIMEOUT_S = 15

# --- SUPABASE ---
SUPABASE_URL = ""  # https://your-project.supabase.co
SUPABASE_KEY = ""  # anon / publishable key
SUPABASE_TABLE = "readings"
DEVICE_ID = "esp32-aqua-01"
# Optional RLS device account (leave empty if using anon insert policy)
DEVICE_EMAIL = ""
DEVICE_PASSWORD = ""

# --- GITHUB / UGIT OTA ---
GITHUB_USER = "anak-nolep"
GITHUB_REPO = "iot_mpy"
GITHUB_BRANCH = "main"
GITHUB_TOKEN = ""  # leave empty for public repo
UGIT_AUTO_UPDATE = False
UGIT_INTERVAL_DAYS = 1
UGIT_IGNORE = ["/env.py", "/lib", "/config.json", "/.backup", "/log.txt", "/queue.jsonl"]
UGIT_RESET_AFTER = False

# --- LOCAL FALLBACK FS ---
FS_LOG_FILE = "/log.txt"
FS_QUEUE_FILE = "/queue.jsonl"
FS_MAX_LOG_BYTES = 32768
FS_MAX_QUEUE_LINES = 100

# --- PINS (ESP32-S3: ADC1 is GPIO 1-10, do NOT use GPIO 32-39) ---
# TDS (DFRobot Analog TDS Sensor, ADC1 pin recommended with WiFi)
TDS_PIN = 4
TDS_SAMPLES = 30
TDS_VREF = 3.3

# PH (DFRobot Analog pH Sensor, with voltage divider to protect ESP32-S3 3.3V ADC)
# Divider: sensor_out --[R1]--+--[R2]-- GND ; ADC reads at '+'
# Set PH_VDIV_R1 = 0 if reading directly without divider (not recommended for 5V sensor).
PH_PIN = 5
PH_SAMPLES = 30
PH_VREF = 3.3
PH_VDIV_R1 = 10000
PH_VDIV_R2 = 20000
# Calibration: ph = PH_SLOPE * sensor_voltage + PH_OFFSET
# Measure buffer pH 7.0 and pH 4.0 voltages to tune these values.
PH_SLOPE = -5.70
PH_OFFSET = 21.34

# THERMISTOR (10k NTC beta 3950, divider with 10k reference resistor)
THERMISTOR_PIN = 6
THERMISTOR_SAMPLES = 15
THERMISTOR_VREF = 3.3
THERMISTOR_R_REF = 10000
THERMISTOR_R0 = 10000
THERMISTOR_T0_K = 298.15
THERMISTOR_BETA = 3950
DEFAULT_TEMP_C = 25.0

# RELAY / OTHER
RELAY_PIN = 15
RELAY_ACTIVE_LOW = True

# LED HEARTBEAT (ESP32-S3 DevKitC-1 built-in NeoPixel: GPIO 48; some boards use 38)
LED_PIN = 48
LED_IS_NEOPIXEL = True
LED_BLINK_S = 1.0

# --- AQUACULTURE THRESHOLDS ---
PH_MIN = 6.5
PH_MAX = 8.5
TDS_MAX = 500.0
TEMP_MIN = 24.0
TEMP_MAX = 30.0

# --- LOOP INTERVALS (seconds) ---
READ_INTERVAL_S = 10
PUSH_INTERVAL_S = 60

# --- OTHER (msg) ---
welcome = "iot_mpy aquaculture node booted"
fail_fetch = "Failed to sync data with remote service"
