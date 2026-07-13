from datetime import datetime


class ExitManager:
    def __init__(self, config, binance, database, telegram):
        self.cfg = config
        self.binance = binance
        self.db = database
        self.telegram = telegram

    def pnl_estimated(self, trade, current_price):
        if trade["direction"] == "LARGO":
            pnl_percent = (
                (current_price - trade["entry_price"])
                / trade["entry_price"]
            ) * 100
        else:
            pnl_percent = (
                (trade["entry_price"] - current_price)
                / trade["entry_price"]
            ) * 100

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

    def elapsed_minutes(self, trade):
        try:
            opened_at = datetime.fromisoformat(trade["opened_at"])
        except (KeyError, TypeError, ValueError):
            return 0.0

        return max(
            0.0,
            (datetime.now() - opened_at).total_seconds() / 60
        )

    def classify_position(
        self,
        trade,
        current_price,
        live_score=None
    ):
        """
        Clasifica una posición sin ejecutar ningún cierre.

        Estados:
        - ACTIVE: sigue desarrollándose normalmente.
        - STAGNANT: lleva tiempo abierta y casi no avanzó.
        - DETERIORATED: perdió demasiada calidad respecto de la entrada.
        """

        if not self.cfg.position_state_enabled:
            return {
                "state": "ACTIVE",
                "reason": "classification_disabled",
                "elapsed_minutes": self.elapsed_minutes(trade),
                "progress_atr": 0.0,
                "entry_score": int(trade.get("score", 0) or 0),
                "live_score": live_score,
            }

        entry_price = float(trade["entry_price"])
        atr = float(trade.get("atr", 0) or 0)
        entry_score = int(trade.get("score", 0) or 0)
        elapsed = self.elapsed_minutes(trade)

        if atr > 0:
            if trade["direction"] == "LARGO":
                favorable_progress = current_price - entry_price
            else:
                favorable_progress = entry_price - current_price

            progress_atr = max(0.0, favorable_progress / atr)
        else:
            progress_atr = 0.0

        state = "ACTIVE"
        reason = "normal_progress"

        if live_score is not None:
            score_drop = entry_score - live_score

            if (
                live_score <= self.cfg.deterioration_score_threshold
                or score_drop >= self.cfg.deterioration_score_drop
            ):
                state = "DETERIORATED"
                reason = (
                    f"score deteriorado: entrada={entry_score}, "
                    f"actual={live_score}, caída={score_drop}"
                )

        if (
            state == "ACTIVE"
            and elapsed >= self.cfg.stagnation_min_minutes
            and progress_atr <= self.cfg.stagnation_max_progress_atr
        ):
            state = "STAGNANT"
            reason = (
                f"avance={progress_atr:.2f} ATR "
                f"en {elapsed:.0f} minutos"
            )

        return {
            "state": state,
            "reason": reason,
            "elapsed_minutes": elapsed,
            "progress_atr": progress_atr,
            "entry_score": entry_score,
            "live_score": live_score,
        }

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

            print(
                f"   🟡 Break Even activado "
                f"{trade['symbol']}: SL @ {result['be_price']}"
            )

            self.telegram.send(
                f"🟡 Break Even activado\n"
                f"{trade['symbol']}\n"
                f"SL @ {result['be_price']}"
            )

        except Exception as e:
            print(
                f"   ❌ Error activando Break Even "
                f"{trade['symbol']}: {e}"
            )

    def exit_reason(self, trade, current_price, pnl_percent):
        opened_at = datetime.fromisoformat(trade["opened_at"])

        elapsed_hours = (
            datetime.now() - opened_at
        ).total_seconds() / 3600

        if (
            elapsed_hours >= self.cfg.stale_trade_hours
            and abs(pnl_percent) <= self.cfg.stale_trade_abs_pnl_pct
        ):
            return "STALE_TIME_EXIT"

        if (
            elapsed_hours >= self.cfg.positive_time_exit_hours
            and pnl_percent >= self.cfg.positive_time_exit_min_pct
        ):
            return "POSITIVE_TIME_EXIT"

        if elapsed_hours >= self.cfg.max_trade_hours:
            return "TIME_EXIT"

        if (
            elapsed_hours >= self.cfg.profit_lock_hours
            and pnl_percent >= self.cfg.profit_lock_min_pct
        ):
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