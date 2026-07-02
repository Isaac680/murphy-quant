from binance.client import Client
import os

client = Client(
    os.getenv("BINANCE_TESTNET_API_KEY"),
    os.getenv("BINANCE_TESTNET_API_SECRET"),
    testnet=True
)

print("\n=== BALANCE ===")
print(client.futures_account_balance())

print("\n=== POSICIONES ===")
print(client.futures_position_information())

print("\n=== ORDENES ABIERTAS ===")
print(client.futures_get_open_orders())