from binance.client import Client
import os

client = Client(
    os.getenv("BINANCE_TESTNET_API_KEY"),
    os.getenv("BINANCE_TESTNET_API_SECRET"),
    testnet=True
)

client.FUTURES_URL = "https://testnet.binancefuture.com/fapi"

symbol = "SOLUSDT"

positions = client.futures_position_information(symbol=symbol)
position = positions[0]

position_amt = float(position["positionAmt"])

if position_amt == 0:
    print(f"No hay posición abierta en {symbol}")
else:
    side = "SELL" if position_amt > 0 else "BUY"
    qty = abs(position_amt)

    print(f"Cerrando {symbol}...")
    print(f"Posición actual: {position_amt}")
    print(f"Lado de cierre: {side}")
    print(f"Cantidad: {qty}")

    client.futures_cancel_all_open_orders(symbol=symbol)

    order = client.futures_create_order(
        symbol=symbol,
        side=side,
        type="MARKET",
        quantity=qty,
        reduceOnly=True
    )

    print(order)