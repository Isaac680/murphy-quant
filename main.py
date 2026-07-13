import time
import queue
import threading

from config import load_config, save_config

from core.utils import ensure_dirs

from services.database import Database
from services.telegram_manager import TelegramManager
from services.binance_manager import BinanceManager

from core.risk_manager import RiskManager
from core.exit_manager import ExitManager
from core.trade_manager import TradeManager
from core.strategy import Strategy
from core.statistics import Statistics


class TradingBotApp:
    def __init__(self):
        ensure_dirs()
        
        self.cfg = load_config()
        self.db = Database(self.cfg.db_file)
        self.telegram = TelegramManager()
        self.binance = BinanceManager(self.cfg)
        self.risk = RiskManager(self.cfg, self.db)

        self.exit_manager = ExitManager(
            self.cfg,
            self.binance,
            self.db,
            self.telegram
        )

        self.strategy = Strategy(
            self.cfg,
            self.binance,
            self.db
        )

        self.trades = TradeManager(
            self.cfg,
            self.binance,
            self.db,
            self.exit_manager,
            self.risk,
            self.telegram,
            self.strategy
        )

        self.stats = Statistics(
            self.db,
            self.trades,
            self.binance
        )

        self.command_queue = queue.Queue()
        self.running = True

        self.trades.start()
        self.start_command_listener()
        self.print_menu()

    def start_command_listener(self):
        def listener():
            while self.running:
                try:
                    cmd = input()
                    self.command_queue.put(cmd)
                except EOFError:
                    break
                except Exception:
                    break
        threading.Thread(target=listener, daemon=True).start()

    def print_menu(self):
        print("=" * 60)
        print("🏛️ TRADING BOT REAL v3.0")
        print("=" * 60)
        print(f"🎯 Nocional objetivo: ${self.cfg.trade_notional_usdt:.2f}")
        print(f"📌 Máx posiciones: {self.cfg.max_concurrent_positions}")
        print(f"🛑 Pérdida diaria máx: ${self.cfg.daily_loss_limit_usdt:.2f}")
        print(f"🎯 Score mínimo: {self.cfg.score_threshold}/100")
        print(f"⏱️ Máximo trade: {self.cfg.max_trade_hours}h")
        print(f"🟡 Break Even: {'✅' if self.cfg.break_even_enabled else '❌'} al {self.cfg.break_even_trigger_pct_to_tp*100:.0f}% hacia TP2")
        print(f"⚙️ Modo: {self.cfg.mode}")
        print(f"🔌 Binance REAL: {'✅' if self.binance.connected else '❌'}")
        print(f"🪙 Activos: {', '.join(self.cfg.symbols)}")
        print("=" * 60)
        print("\n📋 COMANDOS:")
        print("   1 = Análisis | 3 = REAL | 4 = Paper")
        print("   s = Estado | s-open = abiertas | s-real = cuenta real")
        print("   s-binance = sync | s-dashboard | s-stats | s-historial | s-exit")
        print("   s-size 1 | s-threshold 75 | s-maxhours 8")
        print("   x = cerrar posiciones | q = salir\n")

    def process_commands(self):
        while not self.command_queue.empty():
            cmd = self.command_queue.get_nowait().strip().lower()
            if not cmd:
                continue

            if cmd == "1":
                self.cfg.mode = "ANALISIS"
                save_config(self.cfg)
                print("✅ Modo ANÁLISIS")

            elif cmd == "3":
                if not self.binance.connected:
                    print("❌ Binance REAL no conectado")
                else:
                    print("\n" + "!" * 60)
                    print("⚠️ MODO REAL ACTIVADO")
                    print("Este modo envía órdenes reales a Binance Futures.")
                    print(f"Nocional objetivo: ${self.cfg.trade_notional_usdt:.2f}")
                    print(f"Máximo posiciones: {self.cfg.max_concurrent_positions}")
                    print("!" * 60 + "\n")
                    self.cfg.mode = "REAL"
                    save_config(self.cfg)

            elif cmd == "4":
                self.cfg.mode = "PAPER"
                save_config(self.cfg)
                print("✅ Modo PAPER")

            elif cmd == "s":
                self.show_status()

            elif cmd == "s-open":
                self.show_open()

            elif cmd == "s-real":
                self.show_real()

            elif cmd == "s-binance":
                self.show_sync()

            elif cmd in ("s-dashboard", "s-stats"):
                self.stats.print_dashboard()

            elif cmd == "s-historial":
                self.show_history()

            elif cmd == "s-exit":
                self.show_exit()

            elif cmd.startswith("s-size"):
                parts = cmd.split()
                if len(parts) > 1:
                    self.set_size(parts[1])

            elif cmd.startswith("s-threshold"):
                parts = cmd.split()
                if len(parts) > 1:
                    self.set_threshold(parts[1])

            elif cmd.startswith("s-maxhours"):
                parts = cmd.split()
                if len(parts) > 1:
                    self.set_maxhours(parts[1])

            elif cmd == "x":
                self.trades.close_all()

            elif cmd == "q":
                self.running = False
                return False

            else:
                print(f"❌ Comando no reconocido: {cmd}")

        return True

    def set_size(self, value):
        try:
            size = float(value)
            if 1 <= size <= 25:
                self.cfg.trade_notional_usdt = size
                save_config(self.cfg)
                print(f"✅ Tamaño objetivo: ${size:.2f}")
            else:
                print("❌ Usá entre 1 y 25 USDT")
        except Exception:
            print("❌ Uso: s-size 1")

    def set_threshold(self, value):
        try:
            threshold = int(value)
            if 50 <= threshold <= 95:
                self.cfg.score_threshold = threshold
                save_config(self.cfg)
                print(f"✅ Score mínimo: {threshold}/100")
        except Exception:
            print("❌ Uso: s-threshold 75")

    def set_maxhours(self, value):
        try:
            hours = float(value)
            if 1 <= hours <= 168:
                self.cfg.max_trade_hours = hours
                save_config(self.cfg)
                print(f"✅ Tiempo máximo: {hours}h")
        except Exception:
            print("❌ Uso: s-maxhours 8")

    def show_status(self):
        self.trades.sync_from_binance()
        print("\n" + "=" * 50)
        print("📊 ESTADO")
        print("=" * 50)
        print(f"Modo: {self.cfg.mode}")
        print(f"Nocional objetivo: ${self.cfg.trade_notional_usdt:.2f}")
        print(f"Score mínimo: {self.cfg.score_threshold}/100")
        print(f"Max posiciones: {self.cfg.max_concurrent_positions}")
        print(f"Trades activos: {len(self.trades.active_positions)}")
        print(f"PNL cerrado hoy REAL: ${self.db.today_real_pnl():.4f}")
        print(f"Binance REAL: {'✅' if self.binance.connected else '❌'}")
        print("=" * 50 + "\n")

    def show_open(self):
        self.trades.sync_from_binance()
        print("\n" + "=" * 85)
        print("📌 POSICIONES ABIERTAS")
        print("=" * 85)
        if not self.trades.active_positions:
            print("No hay posiciones abiertas.")
        else:
            total = 0.0
            for t in self.trades.active_positions:
                total += t.get("pnl", 0)
                print(
                    f"{t['symbol']:<8} {t['direction']:<5} {t['mode']:<5} "
                    f"qty:{t.get('quantity', 0):<10.6f} entry:{t['entry_price']:<10.4f} "
                    f"mark:{t.get('current_price', 0):<10.4f} pnl:${t.get('pnl', 0):<9.4f}"
                )
            print("-" * 85)
            print(f"PNL flotante total: ${total:.4f}")
        print("=" * 85 + "\n")

    def show_real(self):
        if not self.binance.connected:
            print("❌ Binance REAL no conectado")
            return
        try:
            account = self.binance.account()
            print("\n" + "=" * 60)
            print("💰 BINANCE FUTURES REAL")
            print("=" * 60)
            print(f"Balance total: ${float(account['totalWalletBalance']):.4f}")
            print(f"Disponible: ${float(account['availableBalance']):.4f}")
            print(f"PNL no realizado: ${float(account['totalUnrealizedProfit']):.4f}")
            print(f"PNL cerrado hoy DB: ${self.db.today_real_pnl():.4f}")
            print("=" * 60 + "\n")
        except Exception as e:
            print(f"❌ Error leyendo cuenta real: {e}")

    def show_sync(self):
        self.trades.sync_from_binance()
        raw = self.binance.positions_raw()
        binance_symbols = {p["symbol"] for p in raw}
        bot_symbols = {t["symbol"] for t in self.trades.active_positions if t.get("mode") == "REAL"}
        print("\n" + "=" * 80)
        print("🔄 SYNC BINANCE REAL ↔ BOT")
        print("=" * 80)
        print(f"Binance posiciones: {sorted(binance_symbols)}")
        print(f"Bot posiciones:     {sorted(bot_symbols)}")
        print(f"Solo Binance:       {sorted(binance_symbols - bot_symbols)}")
        print(f"Solo Bot:           {sorted(bot_symbols - binance_symbols)}")
        print("=" * 80 + "\n")

    def show_history(self):
        rows = self.db.last_trades(10)
        if not rows:
            print("📭 No hay historial")
            return
        print("\n" + "=" * 95)
        print("📜 ÚLTIMOS 10 TRADES")
        print("=" * 95)
        for opened_at, symbol, direction, mode, status, pnl, pct, reason in rows:
            print(
                f"{opened_at[:19]} | {symbol:<8} | {direction:<5} | {mode:<5} | "
                f"{status:<6} | PnL: ${pnl or 0:.4f} | {pct or 0:+.2f}% | {reason or '-'}"
            )
        print("=" * 95 + "\n")

    def show_exit(self):
        print("\n" + "=" * 60)
        print("🚪 CONFIGURACIÓN DE SALIDAS v3.0")
        print("=" * 60)
        print(f"Break Even: {'✅' if self.cfg.break_even_enabled else '❌'}")
        print(f"Activación BE: {self.cfg.break_even_trigger_pct_to_tp*100:.0f}% del camino a TP2")
        print(f"Salida estancada: {self.cfg.stale_trade_hours}h si PnL abs <= {self.cfg.stale_trade_abs_pnl_pct:.2f}%")
        print(f"Salida positiva por tiempo: {self.cfg.positive_time_exit_hours}h si PnL >= {self.cfg.positive_time_exit_min_pct:.2f}%")
        print(f"Tiempo máximo absoluto: {self.cfg.max_trade_hours}h")
        print("=" * 60 + "\n")

    def run(self, interval_minutes=15):
        print(f"\n🏛️ BOT INICIADO | Intervalo: {interval_minutes} min | Modo: {self.cfg.mode}")
        print("=" * 60)
        cycle = 0

        while self.running:
            cycle += 1

            if not self.process_commands():
                break

            self.trades.monitor()

            print("\n" + "=" * 50)
            print(f"CICLO {cycle}")
            print(f"Modo: {self.cfg.mode} | Activos: {len(self.trades.active_positions)}")
            print("=" * 50)

            for symbol in self.cfg.symbols:
                if not self.running:
                    break

                can, reason = self.trades.can_open(symbol)
                if not can:
                    print(f"   ⏸️ {symbol}: {reason}")
                    continue

                signal = self.strategy.analyze(symbol)
                if signal:
                    print(f"\n🔔 SEÑAL: {signal['symbol']} {signal['direction']} | Score: {signal['score']}/100")

                    if self.cfg.mode == "PAPER":
                        self.trades.open_paper(signal)
                    elif self.cfg.mode == "REAL":
                        self.trades.open_real(signal)
                    elif self.cfg.mode == "ANALISIS":
                        print("   👁️ Modo análisis: no se abre trade.")

                    time.sleep(1)

            print(f"\n⏳ Próximo ciclo en {interval_minutes} min | Trades activos: {len(self.trades.active_positions)}")
            print("   Comandos: s | s-open | s-real | s-binance | s-dashboard | s-historial | s-exit | 3 | 4 | q")

            for _ in range(interval_minutes * 60):
                time.sleep(1)
                if not self.process_commands():
                    break

        save_config(self.cfg)
        print("\n🛑 BOT DETENIDO")
        print("💾 Configuración guardada")


if __name__ == "__main__":
    app = TradingBotApp()
    app.run(interval_minutes=15)
