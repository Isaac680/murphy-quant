from datetime import datetime
from core import indicators


class Strategy:
    def __init__(self, config, binance, database):
        self.cfg = config
        self.binance = binance
        self.db = database

    def calculate_live_score(self, symbol, expected_direction=None):
        """
        Recalcula la calidad actual de una señal sin abrir operaciones.

        expected_direction:
            Dirección de la posición existente: "LARGO" o "CORTO".

        Devuelve un diccionario con score e indicadores.
        Si no puede analizar, devuelve None.
        """

        df = self.binance.klines(symbol, "1h", 250)

        if df is None or len(df) < 220:
            print(f"   ⚠️ {symbol}: datos insuficientes para live score")
            return None

        structure = indicators.market_structure(df)

        if structure == "LATERAL":
            market_direction = "LATERAL"
        else:
            market_direction = (
                "LARGO"
                if structure == "ALCISTA"
                else "CORTO"
            )

        # Para evaluar una posición existente usamos su dirección original.
        # Así medimos si los indicadores todavía respaldan esa operación.
        direction_to_score = (
            expected_direction
            if expected_direction in ("LARGO", "CORTO")
            else market_direction
        )

        if direction_to_score == "LATERAL":
            return {
                "symbol": symbol,
                "structure": structure,
                "market_direction": market_direction,
                "expected_direction": expected_direction,
                "direction_matches": False,
                "score": 0,
                "ema_score": 0,
                "rsi_score": 0,
                "macd_score": 0,
                "volume_score": 0,
                "rsi_value": None,
                "volume_ratio": None,
                "atr": None,
                "current_price": float(df["close"].iloc[-1]),
            }

        ema_s = indicators.ema_score(
            df,
            direction_to_score
        )

        rsi_s, rsi_value = indicators.rsi_score(
            df,
            direction_to_score
        )

        macd_s = indicators.macd_score(
            df,
            direction_to_score
        )

        vol_s, volume_ratio = indicators.volume_score(df)

        total_score = (
            ema_s
            + rsi_s
            + macd_s
            + vol_s
        )

        atr = indicators.atr(df)
        current_price = float(df["close"].iloc[-1])

        direction_matches = (
            market_direction == direction_to_score
        )

        return {
            "symbol": symbol,
            "structure": structure,
            "market_direction": market_direction,
            "expected_direction": direction_to_score,
            "direction_matches": direction_matches,
            "score": total_score,
            "ema_score": ema_s,
            "rsi_score": rsi_s,
            "macd_score": macd_s,
            "volume_score": vol_s,
            "rsi_value": rsi_value,
            "volume_ratio": volume_ratio,
            "atr": atr,
            "current_price": current_price,
        }

    def analyze(self, symbol):
        df = self.binance.klines(symbol, "1h", 250)
        if df is None or len(df) < 220:
            print(f"   ❌ {symbol}: datos insuficientes")
            return None

        structure = indicators.market_structure(df)
        if structure == "LATERAL":
            print(f"   ➖ {symbol}: lateral")
            return None

        direction = "LARGO" if structure == "ALCISTA" else "CORTO"

        ema_s = indicators.ema_score(df, direction)
        rsi_s, rsi_value = indicators.rsi_score(df, direction)
        macd_s = indicators.macd_score(df, direction)
        vol_s, volume_ratio = indicators.volume_score(df)
        total_score = ema_s + rsi_s + macd_s + vol_s

        atr = indicators.atr(df)
        if atr is None:
            return None

        current_price = float(df["close"].iloc[-1])

        if atr / current_price > 0.08:
            print(f"   ⚠️ {symbol}: volatilidad extrema")
            return None

        if direction == "LARGO":
            stop_loss = current_price - atr * 1.5
            tp1 = current_price + atr * 1.5
            tp2 = current_price + atr * 2.5
            tp3 = current_price + atr * 4.0
            risk = current_price - stop_loss
        else:
            stop_loss = current_price + atr * 1.5
            tp1 = current_price - atr * 1.5
            tp2 = current_price - atr * 2.5
            tp3 = current_price - atr * 4.0
            risk = stop_loss - current_price

        reward = abs(tp2 - current_price)
        rr_ratio = round(reward / risk, 2) if risk > 0 else 0

        print(
            f"   📊 {symbol}: {structure} {direction} | "
            f"EMA:{ema_s} RSI:{rsi_s} MACD:{macd_s} VOL:{vol_s} "
            f"TOTAL:{total_score}/100 | RR:{rr_ratio}"
        )

        result = "signal"

        if total_score < self.cfg.score_threshold:
            result = "score_low"

        elif rr_ratio < self.cfg.min_rr_ratio:
            result = "rr_low"

        elif vol_s < self.cfg.min_volume_score:
            result = "volume_low"

        elif rsi_s < self.cfg.min_rsi_score:
            result = "rsi_low"
            
        self.db.save_analysis({
            "symbol": symbol,
            "structure": structure,
            "direction": direction,
            "score": total_score,
            "ema_score": ema_s,
            "rsi_score": rsi_s,
            "macd_score": macd_s,
            "volume_score": vol_s,
            "rsi_value": rsi_value,
            "atr": atr,
            "rr_ratio": rr_ratio,
            "result": result,
        })

        if result != "signal":
            print(f"   ⛔ {symbol}: descartado por {result}")
            return None

        qty, notional = self.binance.quantity_and_notional(symbol, current_price, self.cfg.trade_notional_usdt)
        if not qty:
            return None

        return {
            "symbol": symbol,
            "direction": direction,
            "entry_price": round(current_price, 6),
            "current_price": round(current_price, 6),
            "stop_loss": round(stop_loss, 6),
            "tp1": round(tp1, 6),
            "tp2": round(tp2, 6),
            "tp3": round(tp3, 6),
            "score": total_score,
            "rr_ratio": rr_ratio,
            "quantity": qty,
            "position_usdt": notional,
            "margin_required": round(notional / self.cfg.leverage, 4),
            "leverage": self.cfg.leverage,
            "atr": round(atr, 6),
            "opened_at": datetime.now().isoformat(),
            "fee": notional * self.cfg.taker_fee,
            "max_profit": 0,
            "max_drawdown": 0,
            "break_even_done": False,
        }
