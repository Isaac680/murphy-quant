import os
import time
import pandas as pd
from dotenv import load_dotenv
from binance.client import Client
from core.utils import round_step, round_tick

load_dotenv()

class BinanceManager:

    def latest_income_for_symbol(self, symbol):
        if not self.connected:
            return None

        try:
            incomes = self.client.futures_income_history(
                symbol=symbol,
                incomeType="REALIZED_PNL",
                limit=10,
                recvWindow=10000
            )

            if not incomes:
                return None

            incomes = sorted(
                incomes,
                key=lambda x: int(x.get("time", 0)),
                reverse=True
            )

            latest = incomes[0]

            return {
                "symbol": latest.get("symbol"),
                "income": float(latest.get("income", 0)),
                "time": latest.get("time")
            }

        except Exception as e:
            print(f"⚠️ No se pudo leer PnL realizado de {symbol}: {e}")
            return None

    def __init__(self, config):
        self.cfg = config
        self.client = None
        self.connected = False
        self.exchange_info_cache = {}
        self.connect()

    def connect(self):
        api_key = os.getenv("BINANCE_API_KEY", "")
        api_secret = os.getenv("BINANCE_API_SECRET", "")

        if not api_key or not api_secret:
            print("⚠️ No hay API keys reales configuradas.")
            return False

        try:
            self.client = Client(api_key, api_secret)
            account = self.client.futures_account()
            self.connected = True
            print(f"✅ Conectado a Binance Futures REAL | Balance: {float(account['totalWalletBalance']):.2f} USDT")
            return True
        except Exception as e:
            print(f"❌ Error conectando Binance REAL: {e}")
            self.connected = False
            return False

    def account(self):
        return self.client.futures_account()

    def klines(self, symbol, interval, limit=250):
        if not self.connected:
            return None

        for attempt in range(4):
            try:
                klines = self.client.futures_klines(symbol=symbol, interval=interval, limit=limit)
                df = pd.DataFrame(klines, columns=[
                    "timestamp", "open", "high", "low", "close", "volume",
                    "close_time", "quote_asset_volume", "number_of_trades",
                    "taker_buy_base_asset_volume", "taker_buy_quote_asset_volume", "ignore"
                ])
                for col in ["open", "high", "low", "close", "volume"]:
                    df[col] = pd.to_numeric(df[col], errors="coerce")
                df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
                df.set_index("timestamp", inplace=True)
                df.dropna(subset=["open", "high", "low", "close", "volume"], inplace=True)
                return df
            except Exception as e:
                print(f"   ⚠️ {symbol} klines intento {attempt+1}/4: {e}")
                time.sleep(min(2 ** attempt, 8))
        return None

    def filters(self, symbol):
        if symbol in self.exchange_info_cache:
            return self.exchange_info_cache[symbol]

        info = self.client.futures_exchange_info()
        for s in info["symbols"]:
            if s["symbol"] != symbol:
                continue

            fs = {f["filterType"]: f for f in s["filters"]}
            lot = fs.get("LOT_SIZE", {})
            market_lot = fs.get("MARKET_LOT_SIZE", lot)
            price_filter = fs.get("PRICE_FILTER", {})
            min_notional_filter = fs.get("MIN_NOTIONAL", {}) or fs.get("NOTIONAL", {})

            result = {
                "step_size": float(market_lot.get("stepSize", lot.get("stepSize", "0.001"))),
                "min_qty": float(market_lot.get("minQty", lot.get("minQty", "0.001"))),
                "tick_size": float(price_filter.get("tickSize", "0.01")),
                "min_notional": float(min_notional_filter.get("notional", min_notional_filter.get("minNotional", "5"))),
            }
            self.exchange_info_cache[symbol] = result
            return result

        return None

    def quantity_and_notional(
        self,
        symbol,
        price,
        target_notional=None
    ):
        if not price or price <= 0:
            print(f"   ⛔ {symbol}: precio inválido: {price}")
            return None, None

        f = self.filters(symbol)

        if not f:
            print(f"   ⛔ {symbol}: no se pudieron obtener filtros de Binance")
            return None, None

        step = float(f.get("step_size", 0))
        min_qty = float(f.get("min_qty", 0))
        min_notional = float(f.get("min_notional", 0))

        if step <= 0:
            print(f"   ⛔ {symbol}: step_size inválido: {step}")
            return None, None

        target = (
            float(target_notional)
            if target_notional is not None
            else float(self.cfg.trade_notional_usdt)
        )

        # El objetivo nunca puede estar por debajo del mínimo exigido.
        required_notional = max(target, min_notional)

        # Se calcula directamente la cantidad necesaria.
        raw_qty = required_notional / price

        # Redondear hacia arriba al siguiente múltiplo del step.
        import math

        steps_required = math.ceil(
            (raw_qty / step) - 1e-12
        )

        qty = steps_required * step

        if qty < min_qty:
            qty = min_qty
    
        qty = round_step(qty, step)
        notional = qty * price

        # Corrección acotada por posibles errores de coma flotante.
        max_adjustments = 10

        for _ in range(max_adjustments):
            if notional + 1e-10 >= min_notional:
                break

            previous_qty = qty
            qty = round_step(qty + step, step)

            if qty <= previous_qty:
                print(
                    f"   ⛔ {symbol}: el redondeo no permite incrementar qty | "
                    f"qty={qty} step={step}"
                )
                return None, None

            notional = qty * price
        else:
            print(
                f"   ⛔ {symbol}: no se pudo alcanzar el mínimo de Binance | "
                f"mínimo=${min_notional:.4f} calculado=${notional:.4f}"
            )
            return None, None

        # Protección de exposición máxima.
        if notional > self.cfg.max_position_notional_usdt:
            print(
                f"   ⛔ {symbol}: mínimo requerido ${notional:.2f} "
                f"supera máximo permitido "
                f"${self.cfg.max_position_notional_usdt:.2f}"
            )
            return None, None

        return qty, notional

   
    def positions_raw(self):
        if not self.connected:
            return None

        try:
            positions = self.client.futures_position_information()
            return [p for p in positions if abs(float(p.get("positionAmt", 0))) > 0]
        except Exception as e:
            print(f"⚠️ Error leyendo posiciones reales: {e}")
            return None

    def position_by_symbol(self, symbol):
        for p in self.positions_raw():
            if p["symbol"] == symbol:
                return p
        return None

    def prepare_symbol(self, symbol):
        try:
            self.client.futures_change_margin_type(symbol=symbol, marginType=self.cfg.margin_type)
        except Exception as e:
            msg = str(e)
            if "No need to change margin type" not in msg and "not modified" not in msg:
                print(f"   ⚠️ Margin type {symbol}: {e}")
        try:
            self.client.futures_change_leverage(symbol=symbol, leverage=self.cfg.leverage)
        except Exception as e:
            print(f"   ⚠️ Leverage {symbol}: {e}")

    def open_market_with_protection(self, signal):
        symbol = signal["symbol"]
        direction = signal["direction"]
        side = "BUY" if direction == "LARGO" else "SELL"
        close_side = "SELL" if direction == "LARGO" else "BUY"
        f = self.filters(symbol)

        qty = signal["quantity"]
        sl_price = round_tick(signal["stop_loss"], f["tick_size"])
        tp_price = round_tick(signal["tp2"], f["tick_size"])

        self.prepare_symbol(symbol)

        entry = self.client.futures_create_order(
            symbol=symbol,
            side=side,
            type="MARKET",
            quantity=qty,
            recvWindow=10000
        )

        time.sleep(0.5)

        sl_id = None
        tp_id = None

        try:
            sl = self.client.futures_create_order(
                symbol=symbol,
                side=close_side,
                type="STOP_MARKET",
                stopPrice=sl_price,
                closePosition=True,
                workingType="MARK_PRICE",
                recvWindow=10000
            )
            sl_id = str(sl.get("orderId"))
        except Exception as e:
            print(f"   ⚠️ No se pudo colocar SL: {e}")

        time.sleep(0.5)

        try:
            tp = self.client.futures_create_order(
                symbol=symbol,
                side=close_side,
                type="TAKE_PROFIT_MARKET",
                stopPrice=tp_price,
                closePosition=True,
                workingType="MARK_PRICE",
                recvWindow=10000
            )
            tp_id = str(tp.get("orderId"))
        except Exception as e:
            print(f"   ⚠️ No se pudo colocar TP: {e}")

        return {
            "entry_order_id": str(entry.get("orderId")),
            "sl_order_id": sl_id,
            "tp_order_id": tp_id,
            "sl_price": sl_price,
            "tp_price": tp_price,
        }

    def cancel_all_orders(self, symbol):
        try:
            self.client.futures_cancel_all_open_orders(symbol=symbol, recvWindow=10000)
        except Exception as e:
            print(f"   ⚠️ No se pudieron cancelar órdenes {symbol}: {e}")

    def close_market(self, symbol, direction, qty):
        close_side = "SELL" if direction == "LARGO" else "BUY"
        f = self.filters(symbol)
        qty = round_step(qty, f["step_size"])
        return self.client.futures_create_order(
            symbol=symbol,
            side=close_side,
            type="MARKET",
            quantity=qty,
            reduceOnly=True,
            recvWindow=10000
        )

    def move_stop_to_break_even(self, trade):
        symbol = trade["symbol"]
        direction = trade["direction"]
        entry = trade["entry_price"]
        close_side = "SELL" if direction == "LARGO" else "BUY"
        f = self.filters(symbol)

        if direction == "LARGO":
            be_price = entry * 1.0005
        else:
            be_price = entry * 0.9995

        be_price = round_tick(be_price, f["tick_size"])
        tp_price = round_tick(trade["tp2"], f["tick_size"])

        self.cancel_all_orders(symbol)

        stop = self.client.futures_create_order(
            symbol=symbol,
            side=close_side,
            type="STOP_MARKET",
            stopPrice=be_price,
            closePosition=True,
            workingType="MARK_PRICE",
            recvWindow=10000
        )

        tp = self.client.futures_create_order(
            symbol=symbol,
            side=close_side,
            type="TAKE_PROFIT_MARKET",
            stopPrice=tp_price,
            closePosition=True,
            workingType="MARK_PRICE",
            recvWindow=10000
        )

        return {
            "sl_order_id": str(stop.get("orderId")),
            "tp_order_id": str(tp.get("orderId")),
            "be_price": be_price,
        }
