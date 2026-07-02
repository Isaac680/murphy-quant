from datetime import datetime
from pathlib import Path


def now_iso() -> str:
    return datetime.now().isoformat()


def ensure_dirs():
    Path("data").mkdir(exist_ok=True)
    Path("logs").mkdir(exist_ok=True)


def decimals_from_step(step: float) -> int:
    text = f"{step:.20f}".rstrip("0")
    if "." not in text:
        return 0
    return len(text.split(".")[1])


def round_step(value: float, step: float) -> float:
    import math
    decimals = decimals_from_step(step)
    return round(math.floor(value / step) * step, decimals)


def round_tick(value: float, tick: float) -> float:
    import math
    decimals = decimals_from_step(tick)
    return round(math.floor(value / tick) * tick, decimals)


def safe_float(value, default=0.0):
    try:
        return float(value)
    except Exception:
        return default
