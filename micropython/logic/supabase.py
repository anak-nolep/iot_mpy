# ONLY PUSH DATA for now
import gc
import logging

from supabase_micro import create_client
import env
from extra_lib import fs

log = logging.getLogger("supabase")

_client = None
_authed = False


def get_client():
    global _client
    if _client is not None:
        return _client
    if not env.SUPABASE_URL or not env.SUPABASE_KEY:
        log.warning("SUPABASE_URL or SUPABASE_KEY is empty; push disabled")
        return None
    _client = create_client(env.SUPABASE_URL, env.SUPABASE_KEY)
    return _client


def ensure_auth():
    global _authed
    client = get_client()
    if client is None:
        return False
    if not env.DEVICE_EMAIL or not env.DEVICE_PASSWORD:
        return True

    try:
        if not _authed:
            res = client.auth.sign_in_with_password(
                env.DEVICE_EMAIL, env.DEVICE_PASSWORD
            )
            if res.get("status_code") == 200:
                _authed = True
                log.info("Supabase device authenticated")
                return True
            log.error("Supabase auth failed: %s", res.get("error"))
            return False

        client.auth.refresh_if_needed(threshold_seconds=300)
        return True
    except Exception as exc:
        log.error("Supabase auth error: %s", exc)
        _authed = False
        return False


def push_reading(payload):
    """Push a single sensor reading dict to Supabase PostgREST table."""
    client = get_client()
    if client is None:
        return False

    if not ensure_auth():
        return False

    gc.collect()
    mem_before = gc.mem_free() if hasattr(gc, "mem_free") else -1
    try:
        res = client.table(env.SUPABASE_TABLE).insert(payload).execute()
        status = res.get("status_code")
        if status in (200, 201, 204):
            log.info(
                "Pushed reading to %s (status=%s mem_before=%d)",
                env.SUPABASE_TABLE,
                status,
                mem_before,
            )
            return True
        log.error("%s (status=%s, error=%s)", env.fail_fetch, status, res.get("error"))
        fs.log_event("ERROR", "supabase", "status={} error={}".format(status, res.get("error")))
        return False
    except Exception as exc:
        log.error("%s: %s (mem_before=%d)", env.fail_fetch, exc, mem_before)
        fs.log_event("ERROR", "supabase", str(exc))
        return False
    finally:
        gc.collect()
