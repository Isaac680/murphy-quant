from datetime import datetime, timedelta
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

        if raw_positions is None:
            print("⚠️ No se pudo sincronizar Binance.")
            return

        if not raw_positions:
            print("✅ Binance REAL sin posiciones abiertas.")
            return

        for pos in raw_positions:
            trade = self.trade_from_binance_position(pos)

            trade["id"] = self.db.save_trade(trade)

            self.active_positions.append(trade)
            self.last_trade_time[trade["symbol"]] = datetime.now()

            print(
                f"🔄 REAL reconstruida desde Binance: "
                f"{trade['symbol']} {trade['direction']}"
            )


    def sync_from_binance(self):
        if not self.binance.connected:
            return

        raw_positions = self.binance.positions_raw()

        # Safety Patch v3.2.1
        if raw_positions is None:
            print("⚠️ Sync cancelado: error leyendo Binance.")
            return

        binance_symbols = {
            p["symbol"] for p in raw_positions
        }

        current_symbols = {
            t["symbol"]
            for t in self.active_positions
            if t.get("mode") == "REAL"
        }


        for trade in list(self.active_positions):

            if trade.get("mode") != "REAL":
                continue


            if trade["symbol"] not in binance_symbols:

                print(
                    f"📊 REAL cerrada detectada en Binance: "
                    f"{trade['symbol']}"
                )

                self.db.close_trade(
                    trade,
                    "REAL_CLOSED",
                    trade.get(
                        "current_price",
                        trade["entry_price"]
                    ),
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


    def trade_from_binance_position(self, pos):

        symbol = pos["symbol"]

        amount = float(pos["positionAmt"])

        entry = float(pos["entryPrice"])

        mark = float(pos["markPrice"])

        unrealized = float(
            pos.get(
                "unRealizedProfit",
                0
            )
        )

        direction = (
            "LARGO"
            if amount > 0
            else "CORTO"
        )

        quantity = abs(amount)

        df = self.binance.klines(
            symbol,
            "1h",
            250
        )


        atr = (
            indicators.atr(df)
            if df is not None and len(df) >= 30
            else entry * 0.01
        )


        if direction == "LARGO":

            stop_loss = entry - atr * 1.5
            tp1 = entry + atr * 1.5
            tp2 = entry + atr * 2.5
            tp3 = entry + atr * 4

        else:

            stop_loss = entry + atr * 1.5
            tp1 = entry - atr * 1.5
            tp2 = entry - atr * 2.5
            tp3 = entry - atr * 4


        return {
            "symbol": symbol,
            "direction": direction,
            "mode": "REAL",

            "entry_price": entry,
            "current_price": mark,

            "quantity": quantity,

            "position_usdt": abs(quantity * entry),

            "leverage": self.cfg.leverage,

            "stop_loss": stop_loss,

            "tp1": tp1,
            "tp2": tp2,
            "tp3": tp3,

            "score": 0,

            "opened_at": datetime.now().isoformat(),

            "status": "OPEN",

            "pnl": unrealized,

            "max_profit": max(
                0,
                unrealized
            ),

            "max_drawdown": min(
                0,
                unrealized
            ),

            "break_even_done": False,
        }


    def update_memory_from_binance(self, symbol, pos):

        for trade in self.active_positions:

            if trade["symbol"] == symbol:

                trade["current_price"] = float(
                    pos["markPrice"]
                )

                trade["pnl"] = float(
                    pos["unRealizedProfit"]
                )


    def can_open(self, symbol):

        self.sync_from_binance()

        last_loss = self.db.last_loss_for_symbol(symbol)

        if last_loss:
            closed_at, pnl, exit_reason = last_loss
            closed_dt = datetime.fromisoformat(closed_at)

            cooldown_until = closed_dt + timedelta(hours=self.cfg.loss_cooldown_hours)

            if datetime.now() < cooldown_until:
                remaining = cooldown_until - datetime.now()
                remaining_minutes = int(remaining.total_seconds() / 60)

                return False, f"loss_cooldown {remaining_minutes}m"


        ok, reason = (
            self.risk_manager.allows_new_trade()
        )


        if not ok:
            return False, reason


        if len(self.active_positions) >= self.cfg.max_concurrent_positions:
            return False, "max_positions"


        if any(
            t["symbol"] == symbol
            for t in self.active_positions
        ):
            return False, "already_open"


        return True, "ok"


    def open_paper(self, signal):

        trade = dict(signal)

        trade["mode"] = "PAPER"

        trade["id"] = self.db.save_trade(trade)

        self.active_positions.append(trade)


    def open_real(self, signal):

        result = self.binance.open_market_with_protection(
            signal
        )


        trade = dict(signal)

        trade["mode"] = "REAL"

        trade["binance_order_id"] = result["entry_order_id"]

        trade["id"] = self.db.save_trade(trade)

        self.active_positions.append(trade)


    def monitor(self):

        self.sync_from_binance()


    def close_all(self):

        self.sync_from_binance()

        self.active_positions = []

        print("✅ Cierre manual solicitado.")