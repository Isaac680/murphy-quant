from datetime import datetime


class ExitManager:
    def __init__(self, config, binance, database, telegram):
        self.cfg = config
        self.binance = binance
        self.db = database
        self.telegram = telegram

    def pnl_estimated(self, trade, current_price):
        if trade["direction"] == "LARGO":
            pnl_percent = ((current_price - trade["entry_price"]) / trade["entry_price"]) * 100
        else:
            pnl_percent = ((trade["entry_price"] - current_price) / trade["entry_price"]) * 100

        gross = trade["position_usdt"] * (pnl_percent / 100)
        fees = trade["position_usdt"] * self.cfg.taker_fee * 2
        return gross - fees, pnl_percent

    def progress_to_tp2(self, trade, current_price):
        entry = trade["entry_price"]
        tp2 = trade["tp2"]

        if trade["direction"] == "LARGO":
            total = tp2 - entry
            progress = current_price - entry
        else:
            total = entry - tp2
            progress = entry - current_price

        if total <= 0:
            return 0.0
        return progress / total

    def maybe_break_even(self, trade, current_price):
        if trade.get("mode") != "REAL":
            return

        if not self.cfg.break_even_enabled:
            return

        if trade.get("break_even_done", False):
            return

        progress = self.progress_to_tp2(trade, current_price)

        if progress < self.cfg.break_even_trigger_pct_to_tp:
            return

        try:
            result = self.binance.move_stop_to_break_even(trade)
            trade["stop_loss"] = result["be_price"]
            trade["binance_sl_order_id"] = result["sl_order_id"]
            trade["binance_tp_order_id"] = result["tp_order_id"]
            trade["break_even_done"] = True
            self.db.update_orders(trade)
            print(f"   🟡 Break Even activado {trade['symbol']}: SL @ {result['be_price']}")
            self.telegram.send(f"🟡 Break Even activado\n{trade['symbol']}\nSL @ {result['be_price']}")
        except Exception as e:
            print(f"   ❌ Error activando Break Even {trade['symbol']}: {e}")

    def exit_reason(self, trade, current_price, pnl_percent):
        opened_at = datetime.fromisoformat(trade["opened_at"])
        elapsed_hours = (datetime.now() - opened_at).total_seconds() / 3600

        if elapsed_hours >= self.cfg.stale_trade_hours and abs(pnl_percent) <= self.cfg.stale_trade_abs_pnl_pct:
            return "STALE_TIME_EXIT"

        if elapsed_hours >= self.cfg.positive_time_exit_hours and pnl_percent >= self.cfg.positive_time_exit_min_pct:
            return "POSITIVE_TIME_EXIT"

        if elapsed_hours >= self.cfg.max_trade_hours:
            return "TIME_EXIT"

        if elapsed_hours >= self.cfg.profit_lock_hours and pnl_percent >= self.cfg.profit_lock_min_pct:
            return "PROFIT_TIME_EXIT"

        if trade.get("mode") == "PAPER":
            if trade["direction"] == "LARGO":
                if current_price <= trade["stop_loss"]:
                    return "STOP_LOSS"
                if current_price >= trade["tp2"]:
                    return "TAKE_PROFIT"
            else:
                if current_price >= trade["stop_loss"]:
                    return "STOP_LOSS"
                if current_price <= trade["tp2"]:
                    return "TAKE_PROFIT"

        return None
