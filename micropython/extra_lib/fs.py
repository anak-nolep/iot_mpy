# Local filesystem fallback system: timestamped clock/event logging & offline reading queue
import json
import os
import time

import env

LOG_FILE = getattr(env, "FS_LOG_FILE", "/log.txt")
QUEUE_FILE = getattr(env, "FS_QUEUE_FILE", "/queue.jsonl")
MAX_LOG_BYTES = getattr(env, "FS_MAX_LOG_BYTES", 32768)
MAX_QUEUE_LINES = getattr(env, "FS_MAX_QUEUE_LINES", 100)


def clock_str():
    """Return current RTC clock string, or uptime if clock is not synced."""
    try:
        t = time.localtime()
        # Treat years before 2024 as unsynced RTC clock
        if t[0] >= 2024:
            return "{:04d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format(
                t[0], t[1], t[2], t[3], t[4], t[5]
            )
    except Exception:
        pass
    try:
        up_s = time.ticks_ms() // 1000
    except Exception:
        up_s = int(time.time())
    return "up+{}s".format(up_s)


def _file_size(path):
    try:
        return os.stat(path)[6]
    except Exception:
        return 0


def _rotate_if_large(path, max_bytes):
    """Trim older half of a text file if it grows past max_bytes."""
    size = _file_size(path)
    if size <= max_bytes:
        return
    try:
        with open(path, "r") as f:
            f.seek(size // 2)
            # Drop partial first line
            f.readline()
            tail = f.read()
        with open(path, "w") as f:
            f.write(tail)
    except Exception:
        pass


def log_event(level, tag, message):
    """Append a clock-stamped log line to local flash fallback log."""
    line = "[{}] {} {}: {}\n".format(clock_str(), level, tag, message)
    try:
        _rotate_if_large(LOG_FILE, MAX_LOG_BYTES)
        with open(LOG_FILE, "a") as f:
            f.write(line)
        return True
    except Exception:
        return False


def log_clock(tag="clock", message="tick"):
    """Record a clock checkpoint into the fallback log."""
    return log_event("INFO", tag, message)


def queue_reading(payload):
    """Persist a sensor reading locally when offline or Supabase push fails."""
    entry = dict(payload)
    entry.setdefault("ts", clock_str())
    try:
        lines = []
        try:
            with open(QUEUE_FILE, "r") as f:
                lines = [ln for ln in f if ln.strip()]
        except OSError:
            lines = []

        lines.append(json.dumps(entry) + "\n")
        if len(lines) > MAX_QUEUE_LINES:
            lines = lines[-MAX_QUEUE_LINES:]

        with open(QUEUE_FILE, "w") as f:
            for ln in lines:
                f.write(ln)
        log_event("WARN", "fs", "Queued offline reading (pending={})".format(len(lines)))
        return True
    except Exception as exc:
        log_event("ERROR", "fs", "Failed to queue reading: {}".format(exc))
        return False


def pending_count():
    """Return number of readings waiting in the local fallback queue."""
    try:
        with open(QUEUE_FILE, "r") as f:
            return sum(1 for ln in f if ln.strip())
    except OSError:
        return 0


def flush_readings(push_fn, max_items=10):
    """Replay queued readings using push_fn(payload) -> bool.

    Stops at the first failed push so ordering is preserved and remaining items
    stay on flash for the next retry cycle.
    """
    try:
        with open(QUEUE_FILE, "r") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
    except OSError:
        return 0

    if not lines:
        return 0

    sent = 0
    remaining = []
    failed = False

    for i, raw in enumerate(lines):
        if failed or sent >= max_items:
            remaining.append(raw)
            continue
        try:
            payload = json.loads(raw)
            # Strip local fallback timestamp unless backend expects it
            payload.pop("ts", None)
        except Exception:
            # Drop corrupted entry instead of blocking the queue forever
            log_event("ERROR", "fs", "Dropped corrupt queue entry")
            continue

        if push_fn(payload):
            sent += 1
        else:
            failed = True
            remaining.append(raw)

    try:
        if remaining:
            with open(QUEUE_FILE, "w") as f:
                for ln in remaining:
                    f.write(ln + "\n")
        else:
            os.remove(QUEUE_FILE)
    except OSError:
        pass

    if sent > 0:
        log_event("INFO", "fs", "Flushed {} queued reading(s), {} left".format(sent, len(remaining)))
    return sent
