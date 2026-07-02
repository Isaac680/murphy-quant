from collections import defaultdict


class Statistics:
    def __init__(self, database, trade_manager, binance):
        self.db = database
        self.trades = trade_manager
        self.binance = binance

    def session_stats(self):
        rows = self.db.all_closed_trades()
        total = len(rows)
        wins = [r for r in rows if float(r[3] or 0) > 0]
        losses = [r for r in rows if float(r[3] or 0) <= 0]
        profit = sum(float(r[3] or 0) for r in wins)
        loss = abs(sum(float(r[3] or 0) for r in losses))
        net = profit - loss
        pf = profit / loss if loss > 0 else 0
        wr = (len(wins) / total * 100) if total else 0
        exp = net / total if total else 0

        return {
            "total": total,
            "wins": len(wins),
            "losses": len(losses),
            "winrate": wr,
            "profit": profit,
            "loss": loss,
            "net": net,
            "profit_factor": pf,
            "expectancy": exp,
        }

    def by_symbol(self):
        rows = self.db.all_closed_trades()
        result = defaultdict(lambda: {"total": 0, "pnl": 0.0, "wins": 0})
        for symbol, direction, mode, pnl, pct, duration, score, reason in rows:
            result[symbol]["total"] += 1
            result[symbol]["pnl"] += float(pnl or 0)
            if float(pnl or 0) > 0:
                result[symbol]["wins"] += 1
        return dict(result)

    def print_dashboard(self):
        stats = self.session_stats()
        print("\n" + "=" * 60)
        print("📊 DASHBOARD BOT v3.0")
        print("=" * 60)
        print(f"Trades cerrados: {stats['total']}")
        print(f"Ganadores: {stats['wins']} | Perdedores: {stats['losses']}")
        print(f"Winrate: {stats['winrate']:.2f}%")
        print(f"Profit total: ${stats['profit']:.4f}")
        print(f"Loss total: ${stats['loss']:.4f}")
        print(f"Net Profit: ${stats['net']:.4f}")
        print(f"Profit Factor: {stats['profit_factor']:.2f}")
        print(f"Expectancy: ${stats['expectancy']:.4f}")
        print(f"Posiciones abiertas: {len(self.trades.active_positions)}")
        print("=" * 60)

        by_symbol = self.by_symbol()
        if by_symbol:
            print("\nPor activo:")
            for sym, data in sorted(by_symbol.items(), key=lambda x: x[1]["pnl"], reverse=True):
                wr = data["wins"] / data["total"] * 100 if data["total"] else 0
                print(f"  {sym:<8} trades:{data['total']:<4} pnl:${data['pnl']:<8.4f} winrate:{wr:.1f}%")
        print()
