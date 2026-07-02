import os
import requests
from dotenv import load_dotenv

load_dotenv()

token = os.getenv("TELEGRAM_TOKEN")
chat_id = os.getenv("TELEGRAM_CHAT_ID")

if not token or not chat_id:
    raise ValueError("Faltan TELEGRAM_TOKEN o TELEGRAM_CHAT_ID en .env")

print("📱 Enviando mensaje de prueba a Telegram...")

url = f"https://api.telegram.org/bot{token}/sendMessage"

response = requests.post(url, json={
    "chat_id": chat_id,
    "text": "✅ ¡Hola! Soy tu bot de trading. Estoy listo para analizar el mercado y enviarte alertas."
})

if response.status_code == 200:
    print("✅ Mensaje enviado con éxito. Revisa Telegram.")
else:
    print(f"❌ Error: {response.text}")