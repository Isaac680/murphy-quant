# cerrar_posiciones_testnet_retry.py
# Cierre robusto de posiciones abiertas en Binance Futures Testnet.
# Maneja timeouts/502 verificando luego si la posicion realmente se cerro.
# Usa:
#   BINANCE_TESTNET_API_KEY
#   BINANCE_TESTNET_API_SECRET

import os
import time
import math
from binance.client import Client

API_KEY = os.getenv("BINANCE_TESTNET_API_KEY", "")
API_SECRET = os.getenv("BINANCE_TESTNET_API_SECRET", "")

client = Client(API_KEY, API_SECRET, testnet=True)
client.FUTURES_URL = "https://testnet.binancefuture.com/fapi"

MAX_ATTEMPTS = 5
WAIT_AFTER_ORDER = 4


def get_filters():
    info = client.futures_exchange_info()
    result = {}
    for s in info["symbols"]:
        symbol = s["symbol"]
        lot = None
        market_lot = None
        for f in s["filters"]:
            if f["filterType"] == "LOT_SIZE":
                lot = f
            elif f["filterType"] == "MARKET_LOT_SIZE":
                market_lot = f

        chosen = market_lot or lot
        if chosen:
            result[symbol] = {
                "step_size": float(chosen["stepSize"]),
                "min_qty": float(chosen["minQty"]),
            }
    return result


FILTERS = get_filters()


def decimals_from_step(step):
    text = f"{step:.20f}".rstrip("0")
    if "." not in text:
        return 0
    return len(text.split(".")[1])


def round_qty(qty, step):
    decimals = decimals_from_step(step)
    return round(math.floor(qty / step) * step, decimals)


def get_open_positions():
    positions = client.futures_position_information()
    return [p for p in positions if abs(float(p.get("positionAmt", 0))) > 0]


def get_position(symbol):
    for p in get_open_positions():
        if p["symbol"] == symbol:
            return p
    return None


def close_symbol(symbol):
    pos = get_position(symbol)

    if not pos:
        print(f"{symbol}: ya no hay posicion abierta.")
        return True

    amt = float(pos["positionAmt"])
    side = "SELL" if amt > 0 else "BUY"
    qty = abs(amt)

    step = FILTERS.get(symbol, {}).get("step_size", 0.001)
    qty = round_qty(qty, step)

    print(f"\nCerrando {symbol} | amt={amt} | side={side} | qty={qty}")

    for attempt in range(1, MAX_ATTEMPTS + 1):
        print(f"Intento {attempt}/{MAX_ATTEMPTS}...")

        try:
            order = client.futures_create_order(
                symbol=symbol,
                side=side,
                type="MARKET",
                quantity=qty,
                reduceOnly=True,
                recvWindow=10000
            )
            print(f"Orden enviada OK | orderId={order.get('orderId')}")

        except Exception as e:
            print(f"Respuesta de Binance con error/timeout: {e}")
            print("El estado puede ser desconocido. Verificando posicion...")

        time.sleep(WAIT_AFTER_ORDER)

        pos_after = get_position(symbol)
        if not pos_after:
            print(f"{symbol}: posicion cerrada correctamente.")
            return True

        remaining_amt = float(pos_after["positionAmt"])
        print(f"{symbol}: todavia abierta | positionAmt={remaining_amt}")

        # Recalcular cantidad por si hubo ejecucion parcial
        amt = remaining_amt
        side = "SELL" if amt > 0 else "BUY"
        qty = round_qty(abs(amt), step)

        time.sleep(3)

    print(f"{symbol}: NO se pudo confirmar cierre despues de {MAX_ATTEMPTS} intentos.")
    return False


print("Leyendo posiciones abiertas en Testnet...")
positions = get_open_positions()

if not positions:
    print("No hay posiciones abiertas.")
    raise SystemExit

for p in positions:
    print(f"{p['symbol']} positionAmt={p['positionAmt']} unrealizedPnL={p['unRealizedProfit']}")

print("\nIniciando cierres...")
for p in positions:
    close_symbol(p["symbol"])

print("\nVerificacion final:")
remaining = get_open_positions()

if not remaining:
    print("Listo: no quedan posiciones abiertas.")
else:
    print("Todavia quedan posiciones:")
    for p in remaining:
        print(f"{p['symbol']} positionAmt={p['positionAmt']} unrealizedPnL={p['unRealizedProfit']}")
