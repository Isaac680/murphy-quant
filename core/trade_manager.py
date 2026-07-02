from datetime import datetime
from core import indicators


class TradeManager:
    def __init__(self, config, binance, database, exit_manager, risk_manager, telegram):
        self.cfg = config
        self.binance = binance
        self.db = database
        self.exit_manager = exit_manager
        self.risk_manager = risk_manager
        self.telegram = telegram
        self.active_positions = []
        self.last_trade_time = {}

    def start(self):
        count = self.db.mark_old_testnet_closed()
        if count:
            print(f"🧹 SQLite: {count} posiciones TESTNET viejas ignoradas/cerradas.")

        self.rebuild_from_binance()

    def rebuild_from_binance(self):
        self.active_positions = []

        if not self.binance.connected:
            return

        raw_positions = self.binance.positions_raw()

        if not raw_positions:
            print("✅ Binance REAL sin posiciones abiertas.")
            return

        for pos in raw_positions:
            trade = self.trade_from_binance_position(pos)
            trade["id"] = self.db.save_trade(trade)
            self.active_positions.append(trade)
            self.last_trade_time[trade["symbol"]] = datetime.now()
            print(f"🔄 REAL reconstruida desde Binance: {trade['symbol']} {trade['direction']} PnL {trade['pnl']:.4f}")

    def sync_from_binance(self):
        if not self.binance.connected:
            return

        raw_positions = self.binance.positions_raw()
        binance_symbols = {p["symbol"] for p in raw_positions}
        current_symbols = {t["symbol"] for t in self.active_positions if t.get("mode") == "REAL"}

        for trade in list(self.active_positions):
            if trade.get("mode") != "REAL":
                continue

            if trade["symbol"] not in binance_symbols:
                print(f"📊 REAL cerrada detectada en Binance: {trade['symbol']}")
                self.db.close_trade(
                    trade,
                    "REAL_CLOSED",
                    trade.get("current_price", trade["entry_price"]),
                    trade.get("pnl", 0),
                    trade.get("pnl_percent", 0)
                )
                self.active_positions.remove(trade)

        for pos in raw_positions:
            symbol = pos["symbol"]
            if symbol in current_symbols:
                self.update_memory_from_binance(symbol, pos)
                continue

            trade = self.trade_from_binance_position(pos)
            trade["id"] = self.db.save_trade(trade)
            self.active_positions.append(trade)
            self.last_trade_time[symbol] = datetime.now()
            print(f"🔄 REAL reconstruida desde Binance: {symbol} {trade['direction']} PnL {trade['pnl']:.4f}")

    def trade_from_binance_position(self, pos):
        symbol = pos["symbol"]
        amt = float(pos["positionAmt"])
        entry = float(pos["entryPrice"])
        mark = float(pos["markPrice"])
        margin = float(pos.get("isolatedMargin", 0) or 0)
        notional = abs(float(pos.get("notional", 0) or 0))
        unrealized = float(pos.get("unRealizedProfit", 0) or 0)

        direction = "LARGO" if amt > 0 else "CORTO"
        quantity = abs(amt)

        df = self.binance.klines(symbol, "1h", 250)
        atr = indicators.atr(df) if df is not None and len(df) >= 30 else entry * 0.01

        if direction == "LARGO":
            stop_loss = entry - atr * 1.5
            tp1 = entry + atr * 1.5
            tp2 = entry + atr * 2.5
            tp3 = entry + atr * 4.0
        else:
            stop_loss = entry + atr * 1.5
            tp1 = entry - atr * 1.5
            tp2 = entry - atr * 2.5
            tp3 = entry - atr * 4.0

        pnl_percent = (unrealized / margin * 100) if margin > 0 else 0

        return {
            "symbol": symbol,
            "direction": direction,
            "mode": "REAL",
            "entry_price": entry,
            "current_price": mark,
            "position_usdt": notional if notional > 0 else abs(quantity * entry),
            "margin_required": margin,
            "quantity": quantity,
            "leverage": self.cfg.leverage,
            "stop_loss": stop_loss,
            "tp1": tp1,
            "tp2": tp2,
            "tp3": tp3,
            "score": 0,
            "rr_ratio": 0,
            "fee": 0,
            "atr": atr,
            "opened_at": datetime.now().isoformat(),
            "status": "OPEN",
            "pnl": unrealized,
            "pnl_percent": pnl_percent,
            "max_profit": max(0, unrealized),
            "max_drawdown": min(0, unrealized),
            "reconstructed": True,
            "break_even_done": False,
            "binance_order_id": None,
            "binance_sl_order_id": None,
            "binance_tp_order_id": None,
        }

    def update_memory_from_binance(self, symbol, pos):
        for trade in self.active_positions:
            if trade["symbol"] == symbol and trade.get("mode") == "REAL":
                mark = float(pos.get("markPrice", trade["current_price"]))
                pnl = float(pos.get("unRealizedProfit", trade.get("pnl", 0)))
                trade["current_price"] = mark
                trade["pnl"] = pnl

                if trade.get("margin_required", 0) > 0:
                    trade["pnl_percent"] = (pnl / trade["margin_required"]) * 100

                if pnl > trade.get("max_profit", 0):
                    trade["max_profit"] = pnl
                if pnl < trade.get("max_drawdown", 0):
                    trade["max_drawdown"] = pnl

    def can_open(self, symbol):
        self.sync_from_binance()

        ok, reason = self.risk_manager.allows_new_trade()
        if not ok:
            return False, reason

        if len(self.active_positions) >= self.cfg.max_concurrent_positions:
            return False, "max_positions"

        if any(t["symbol"] == symbol for t in self.active_positions):
            return False, "already_open"

        if symbol in self.last_trade_time:
            minutes_since = (datetime.now() - self.last_trade_time[symbol]).total_seconds() / 60
            if minutes_since < self.cfg.cooldown_minutes:
                return False, f"cooldown {self.cfg.cooldown_minutes - minutes_since:.0f}m"

        return True, "ok"

    def open_paper(self, signal):
        trade = dict(signal)
        trade["mode"] = "PAPER"
        trade["binance_order_id"] = None
        trade["binance_sl_order_id"] = None
        trade["binance_tp_order_id"] = None
        trade["reconstructed"] = False
        trade["id"] = self.db.save_trade(trade)
        self.active_positions.append(trade)
        self.last_trade_time[trade["symbol"]] = datetime.now()
        print(f"🧪 PAPER TRADE ABIERTO: {trade['symbol']} {trade['direction']}")

    def open_real(self, signal):
        print("\n" + "!" * 60)
        print("⚠️ OPERACIÓN REAL EN BINANCE FUTURES")
        print(f"Símbolo: {signal['symbol']} | Dirección: {signal['direction']} | Qty: {signal['quantity']}")
        print(f"Nocional aprox: ${signal['position_usdt']:.4f} | Margen aprox: ${signal['margin_required']:.4f}")
        print("!" * 60)

        try:
            result = self.binance.open_market_with_protection(signal)
        except Exception as e:
            print(f"❌ Error ejecutando REAL {signal['symbol']}: {e}")
            self.telegram.send(f"❌ Error ejecutando REAL {signal['symbol']}: {e}")
            return

        trade = dict(signal)
        trade["mode"] = "REAL"
        trade["binance_order_id"] = result["entry_order_id"]
        trade["binance_sl_order_id"] = result["sl_order_id"]
        trade["binance_tp_order_id"] = result["tp_order_id"]
        trade["reconstructed"] = False
        trade["id"] = self.db.save_trade(trade)

        self.active_positions.append(trade)
        self.last_trade_time[trade["symbol"]] = datetime.now()

        print(f"✅ REAL TRADE REGISTRADO: {trade['symbol']} {trade['direction']}")
        self.telegram.send(
            f"⚠️ REAL TRADE ABIERTO\n{trade['symbol']} {trade['direction']}\n"
            f"Nocional: ${trade['position_usdt']:.2f}\nQty: {trade['quantity']}"
        )

    def close_real(self, trade, reason):
        raw = self.binance.position_by_symbol(trade["symbol"])
        qty = abs(float(raw["positionAmt"])) if raw else trade.get("quantity", 0)

        if not qty:
            print(f"❌ No hay qty para cerrar {trade['symbol']}")
            return False

        self.binance.cancel_all_orders(trade["symbol"])
        self.binance.close_market(trade["symbol"], trade["direction"], qty)
        print(f"✅ REAL cierre enviado: {trade['symbol']} ({reason})")
        return True

    def monitor(self):
        self.sync_from_binance()

        if not self.active_positions:
            return

        closed = []

        for trade in list(self.active_positions):
            df = self.binance.klines(trade["symbol"], "5m", 2)
            if df is None or df.empty:
                continue

            current_price = float(df["close"].iloc[-1])
            pnl, pnl_percent = self.exit_manager.pnl_estimated(trade, current_price)

            if trade.get("mode") == "REAL":
                raw = self.binance.position_by_symbol(trade["symbol"])
                if raw:
                    pnl = float(raw.get("unRealizedProfit", pnl))
                    current_price = float(raw.get("markPrice", current_price))
                    if trade.get("margin_required", 0) > 0:
                        pnl_percent = (pnl / trade["margin_required"]) * 100

            trade["current_price"] = current_price
            trade["pnl"] = pnl
            trade["pnl_percent"] = pnl_percent

            if pnl > trade.get("max_profit", 0):
                trade["max_profit"] = pnl
            if pnl < trade.get("max_drawdown", 0):
                trade["max_drawdown"] = pnl

            self.exit_manager.maybe_break_even(trade, current_price)
            reason = self.exit_manager.exit_reason(trade, current_price, pnl_percent)

            if reason:
                if trade.get("mode") == "REAL":
                    self.close_real(trade, reason)

                self.db.close_trade(trade, reason, current_price, pnl, pnl_percent)
                self.risk_manager.register_closed_trade(pnl)

                print(f"📊 TRADE CERRADO: {trade['symbol']}")
                print(f"   {reason} | PnL: ${pnl:.4f} ({pnl_percent:+.2f}%)")

                self.telegram.send(
                    f"📊 TRADE CERRADO\n{trade['symbol']} {trade['direction']}\n"
                    f"{reason}\nPnL: ${pnl:.4f} ({pnl_percent:+.2f}%)"
                )

                closed.append(trade)

        for trade in closed:
            if trade in self.active_positions:
                self.active_positions.remove(trade)

        self.sync_from_binance()

    def close_all(self):
        self.sync_from_binance()
        if not self.active_positions:
            print("📭 No hay posiciones abiertas")
            return

        for trade in list(self.active_positions):
            if trade.get("mode") == "REAL":
                self.close_real(trade, "MANUAL_CLOSE")
            self.db.close_trade(
                trade,
                "MANUAL_CLOSE",
                trade.get("current_price", trade["entry_price"]),
                trade.get("pnl", 0),
                trade.get("pnl_percent", 0)
            )
            print(f"   ✅ Cerrada: {trade['symbol']}")

        self.active_positions = []
        print("✅ Cierre manual solicitado para todas las posiciones")
