from datetime import datetime, timedelta


class RiskManager:
    def __init__(self, config, database):
        self.cfg = config
        self.db = database
        self.consecutive_losses = 0
        self.paused_until = None

    def allows_new_trade(self):
        if self.paused_until and datetime.now() < self.paused_until:
            return False, f"pausa activa hasta {self.paused_until.strftime('%H:%M')}"

        today_pnl = self.db.today_real_pnl()
        if today_pnl <= -abs(self.cfg.daily_loss_limit_usdt):
            return False, f"limite diario alcanzado ${today_pnl:.2f}"

        if self.consecutive_losses >= self.cfg.max_consecutive_losses:
            self.paused_until = datetime.now() + timedelta(minutes=self.cfg.pause_minutes_after_losses)
            self.db.log_risk("PAUSE_CONSECUTIVE_LOSSES", f"{self.consecutive_losses} losses")
            return False, f"pausa por {self.consecutive_losses} pérdidas consecutivas"

        return True, "ok"

    def register_closed_trade(self, pnl):
        if pnl > 0:
            self.consecutive_losses = 0
        else:
            self.consecutive_losses += 1
