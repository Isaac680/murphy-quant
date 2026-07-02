# models.py - Modelos simples del bot

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Signal:
    symbol: str
    direction: str
    structure: str
    entry_price: float
    stop_loss: float
    tp1: float
    tp2: float
    tp3: float
    score: int
    rr_ratio: float
    quantity: float
    position_usdt: float
    margin_required: float
    leverage: int
    atr: float


@dataclass
class Trade:
    symbol: str
    direction: str
    mode: str
    entry_price: float
    current_price: float
    position_usdt: float
    margin_required: float
    quantity: float
    leverage: int
    stop_loss: float
    tp1: float
    tp2: float
    tp3: float
    score: int = 0
    rr_ratio: float = 0
    fee: float = 0
    atr: float = 0
    opened_at: datetime = datetime.now()
    id: Optional[int] = None
    status: str = "OPEN"
    pnl: float = 0
    pnl_percent: float = 0
    max_profit: float = 0
    max_drawdown: float = 0
    exit_reason: Optional[str] = None
    binance_order_id: Optional[str] = None
    binance_sl_order_id: Optional[str] = None
    binance_tp_order_id: Optional[str] = None
    reconstructed: bool = False
    break_even_done: bool = False
