import os
import time

import requests
from loguru import logger

_THROTTLE_DIR = "data"


def _throttled(key, seconds):
    if not key or seconds <= 0:
        return False
    path = os.path.join(_THROTTLE_DIR, f".notify_{key}")
    now = time.time()
    try:
        if os.path.exists(path):
            last = float((open(path).read().strip() or "0"))
            if now - last < seconds:
                return True
        os.makedirs(_THROTTLE_DIR, exist_ok=True)
        with open(path, "w") as f:
            f.write(str(now))
    except Exception:
        pass
    return False


def send_notification(text, throttle_key=None, throttle_seconds=0):
    token = os.getenv("TG_BOT_TOKEN", "").strip()
    chat_id = os.getenv("TG_CHAT_ID", "").strip()
    if not token or not chat_id:
        return
    if _throttled(throttle_key, throttle_seconds):
        logger.info("通知处于节流窗口内，跳过本次发送")
        return
    try:
        api = os.getenv("TG_API_BASE", "https://api.telegram.org").rstrip("/")
        resp = requests.post(
            f"{api}/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
            timeout=10,
        )
        if resp.status_code == 200:
            logger.info("✅ Telegram 通知已发送")
        else:
            logger.error(f"Telegram 通知失败: {resp.status_code} {resp.text[:200]}")
    except Exception as e:
        logger.error(f"Telegram 通知异常: {e}")
