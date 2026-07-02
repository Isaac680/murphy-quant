from binance.client import Client
import os

print("Conectando a Binance Futures Testnet...")

api_key = os.getenv("BINANCE_TESTNET_API_KEY")
api_secret = os.getenv("BINANCE_TESTNET_API_SECRET")

client = Client(
    api_key,
    api_secret,
    testnet=True
)

try:
    account = client.futures_account()

    print("Conectado")
    print(f"Balance: {account['totalWalletBalance']} USDT")

    symbol = "BTCUSDT"

    print("\nEnviando orden MARKET de prueba...")

    order = client.futures_create_order(
        symbol=symbol,
        side="BUY",
        type="MARKET",
        quantity=0.001
    )

    print("Orden ejecutada")
    print(f"Order ID: {order['orderId']}")

    print("\nCerrando posicion...")

    close_order = client.futures_create_order(
        symbol=symbol,
        side="SELL",
        type="MARKET",
        quantity=0.001
    )

    print("Posicion cerrada")
    print(f"Order ID cierre: {close_order['orderId']}")

except Exception as e:
    print(f"Error: {e}")