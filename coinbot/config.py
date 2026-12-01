from dataclasses import asdict, dataclass
import os
import re


@dataclass(frozen=True)
class Config:
    symbols: tuple = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT")
    starting_cash: float = 1000
    stake: float = 50
    max_positions: int = 3
    threshold: int = 75
    daily_loss: float = 30
    max_minutes: int = 240
    cooldown_minutes: int = 30
    fee: float = .001
    slippage: float = .0005
    stop_atr: float = 1.5
    min_stop_pct: float = .8
    reward_ratio: float = 1.8
    max_quote_age: float = 15
    auto_buy: bool = True

    def __post_init__(self):
        import math
        for k, v in asdict(self).items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                if not math.isfinite(v) or v < 0:
                    raise ValueError(f"Invalid setting: {k}")
        if not self.symbols or len(self.symbols) > 20 or len(set(self.symbols)) != len(self.symbols):
            raise ValueError("Use 1–20 unique symbols")
        if any(not re.fullmatch(r"[A-Z0-9]{2,20}USDT", s) for s in self.symbols):
            raise ValueError("Only USDT spot symbols are supported")
        if not 50 <= self.threshold <= 100 or not 1 <= self.max_positions <= 20:
            raise ValueError("Invalid signal/position limits")
        if min(self.starting_cash, self.stake, self.max_minutes, self.max_quote_age,
               self.stop_atr, self.min_stop_pct, self.reward_ratio) <= 0:
            raise ValueError("Cash, stake, time and stop settings must be positive")
        if self.fee >= 1 or self.slippage >= 1:
            raise ValueError("Invalid execution costs")

    @classmethod
    def from_env(cls):
        if os.getenv("COINBOT_MODE", "paper") != "paper":
            raise ValueError("This release supports paper mode only; real orders are unavailable")
        return cls(
            symbols=tuple(s.strip().upper() for s in os.getenv("COINBOT_SYMBOLS", "BTCUSDT,ETHUSDT,SOLUSDT,XRPUSDT,BNBUSDT").split(",")),
            stake=float(os.getenv("COINBOT_STAKE", "50")),
            max_positions=int(os.getenv("COINBOT_MAX_POSITIONS", "3")),
            daily_loss=float(os.getenv("COINBOT_DAILY_LOSS", "30")),
            auto_buy=os.getenv("COINBOT_AUTO_BUY", "true").lower() == "true",
        )
