# Trading Bot v3.0

Bot modular para Binance Futures REAL.

## Antes de ejecutar

Configurar API keys como variables de entorno:

```powershell
setx BINANCE_API_KEY "TU_API_KEY_REAL"
setx BINANCE_API_SECRET "TU_SECRET_REAL"
setx TELEGRAM_TOKEN "TU_TELEGRAM_TOKEN"
setx TELEGRAM_CHAT_ID "TU_CHAT_ID"
```

Cerrar y abrir PowerShell luego de usar `setx`.

## Ejecutar

```powershell
python main.py
```

## Comandos

- `1` = Modo análisis
- `3` = Modo REAL
- `4` = Modo PAPER
- `s` = Estado
- `s-real` = Cuenta Binance
- `s-open` = Posiciones abiertas
- `s-binance` = Sincronización Binance/Bot
- `s-dashboard` = Dashboard
- `s-stats` = Estadísticas
- `s-historial` = Últimos trades
- `s-exit` = Configuración de salidas
- `s-size 1` = Cambiar nocional objetivo
- `s-threshold 75` = Cambiar score mínimo
- `s-maxhours 8` = Cambiar máximo de horas
- `x` = Cerrar posiciones
- `q` = Salir

## Seguridad

- Arranca siempre en PAPER.
- No usa Testnet.
- No opera SOLUSDT ni ETHUSDT.
- Binance REAL es la fuente de verdad para posiciones abiertas.
- SQLite se usa para historial y métricas.
