import json
from pathlib import Path
from dataclasses import dataclass, asdict


@dataclass
class BotConfig:
    mode: str = "PAPER"

    min_volume_score: int = 15
    min_rsi_score: int = 15
    loss_cooldown_hours: float = 4.0

    higher_timeframe_enabled: bool = True
    higher_timeframe_interval: str = "4h"

    anti_chase_enabled: bool = True
    max_ema20_distance_atr: float = 1.25

    # ===========================
    # V4 - ESTADO DE POSICIONES
    # ===========================
    position_state_enabled: bool = True

    # Una operación puede considerarse lateral después de este tiempo.
    stagnation_min_minutes: int = 90

    # Movimiento máximo desde la entrada para considerarla estancada.
    stagnation_max_progress_atr: float = 0.25

    # Pérdida de score respecto del score de entrada.
    deterioration_score_drop: int = 25

    # Score absoluto por debajo del cual la señal está deteriorada.
    deterioration_score_threshold: int = 55

    # Cantidad de ciclos consecutivos deteriorados antes de cerrar
    deterioration_confirmation_cycles: int = 2
    deterioration_exit_enabled: bool = False

    capital_usdt: float = 100.0
    trade_notional_usdt: float = 1.0
    max_position_notional_usdt: float = 15.0
    max_concurrent_positions: int = 2
    daily_loss_limit_usdt: float = 5.0
    max_consecutive_losses: int = 3
    pause_minutes_after_losses: int = 120



    score_threshold: int = 85
    min_rr_ratio: float = 1.5
    cooldown_minutes: int = 30

    max_trade_hours: float = 8.0
    profit_lock_hours: float = 4.0
    profit_lock_min_pct: float = 1.0

    break_even_enabled: bool = True
    break_even_trigger_pct_to_tp: float = 0.60
    stale_trade_hours: float = 12.0
    stale_trade_abs_pnl_pct: float = 0.30
    positive_time_exit_hours: float = 24.0
    positive_time_exit_min_pct: float = 0.10

    leverage: int = 3
    margin_type: str = "ISOLATED"
    taker_fee: float = 0.0005

    db_file: str = "data/bot.db"
    log_file: str = "logs/bot.log"

    symbols: tuple = (
        # Majors
        "BTCUSDT",
        "ETHUSDT",
        "BNBUSDT",
        "SOLUSDT",
        "XRPUSDT",

        # Large caps
        "ADAUSDT",
        "DOGEUSDT",
        "AVAXUSDT",
        "LINKUSDT",
        "DOTUSDT",

        # Liquidez media/alta
        "NEARUSDT",
        "LTCUSDT",
        "ATOMUSDT",
        "UNIUSDT",
        "APTUSDT",

        # Alta volatilidad
        "ARBUSDT",
        "OPUSDT",
        "INJUSDT",
        "SUIUSDT",
        "FILUSDT",

        # Extras
        "AAVEUSDT",
        "RUNEUSDT",
        "ETCUSDT",
        "SEIUSDT",
        "TIAUSDT",
    ) 


def load_config(path: str = "bot_config.json") -> BotConfig:
    cfg = BotConfig()
    p = Path(path)

    if not p.exists():
        save_config(cfg, path)
        return cfg

    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        for key, value in data.items():
            if hasattr(cfg, key):
                setattr(cfg, key, value)

        # Seguridad: nunca arrancar en REAL automáticamente.
        if cfg.mode == "REAL":
            print("⚠️ Config estaba en REAL. Forzando PAPER por seguridad.")
            cfg.mode = "PAPER"

        if cfg.mode not in ("PAPER", "ANALISIS"):
            cfg.mode = "PAPER"

        save_config(cfg, path)
        return cfg

    except Exception as e:
        print(f"⚠️ Config inválida. Usando defaults. Error: {e}")
        save_config(cfg, path)
        return cfg


def save_config(cfg: BotConfig, path: str = "bot_config.json") -> None:
    p = Path(path)
    p.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
