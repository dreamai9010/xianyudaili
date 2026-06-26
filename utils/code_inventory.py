import json
import os
from loguru import logger

INVENTORY_PATH = os.path.join("data", "codes.json")


def get_next_code(item_id: str) -> str | None:
    """Pop and return the next available code for item_id. Returns None if empty."""
    if not os.path.exists(INVENTORY_PATH):
        logger.error(f"激活码库文件不存在: {INVENTORY_PATH}")
        return None

    with open(INVENTORY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    codes = data.get(str(item_id), [])
    if not codes:
        logger.warning(f"商品 {item_id} 激活码已耗尽")
        return None

    code = codes.pop(0)
    data[str(item_id)] = codes

    with open(INVENTORY_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    logger.info(f"已分配激活码 [{code}]，商品 {item_id} 剩余 {len(codes)} 个")
    return code


def remaining_count(item_id: str) -> int:
    """Return how many codes are left for item_id."""
    if not os.path.exists(INVENTORY_PATH):
        return 0
    with open(INVENTORY_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return len(data.get(str(item_id), []))
