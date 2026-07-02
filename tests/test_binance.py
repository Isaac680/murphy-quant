import os
from binance.client import Client

API_KEY = os.getenv("BINANCE_TESTNET_API_KEY", "")
API_SECRET = os.getenv("BINANCE_TESTNET_API_SECRET", "")

print("🔌 Conectando a Binance Futures Testnet...")

try:
    client = Client(API_KEY, API_SECRET, testnet=True)

    account = client.futures_account()

    print("✅ Conexión exitosa")
    print(f"💰 Balance: {float(account['totalWalletBalance']):.2f} USDT")

except Exception as e:
    print(f"❌ Error: {e}")