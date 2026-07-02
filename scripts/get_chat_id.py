import os
import requests
from dotenv import load_dotenv

load_dotenv()

token = os.getenv("TELEGRAM_TOKEN")

if not token:
    raise ValueError("Falta TELEGRAM_TOKEN en .env")

print("📱 Obteniendo tu Chat ID...")
print("1. Asegúrate de haber enviado un mensaje a tu bot en Telegram")
print("2. Busca tu bot y envía: /start")
print("3. Luego ejecuta este script")
print()

url = f"https://api.telegram.org/bot{token}/getUpdates"
response = requests.get(url)

if response.status_code == 200:
    data = response.json()
    if data["result"]:
        print("✅ Mensajes encontrados:")
        for update in data["result"]:
            if "message" in update:
                chat_id = update["message"]["chat"]["id"]
                first_name = update["message"]["chat"].get("first_name", "")
                username = update["message"]["chat"].get("username", "")
                print(f"   - Chat ID: {chat_id}")
                print(f"   - Nombre: {first_name}")
                print(f"   - Usuario: @{username}")
                print()
        print(f"📌 Usa este Chat ID: {data['result'][0]['message']['chat']['id']}")
    else:
        print("❌ No hay mensajes. Enviá /start a tu bot y ejecutá de nuevo.")
else:
    print(f"❌ Error: {response.status_code}")
    print(response.text)