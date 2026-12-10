"""Synthetic instruments, quotes and account. All prices are integer cents."""

from dataclasses import asdict, dataclass, field


@dataclass(frozen=True)
class Instrument:
    symbol: str
    name: str
    kind: str  # "equity" or "option"
    bid: int
    ask: int
    multiplier: int = 1
    halted: bool = False


INSTRUMENTS = {
    i.symbol: i
    for i in (
        Instrument("NOVA", "Nova Grid Systems", "equity", 4148, 4152),
        Instrument("KITE", "Kite Freight", "equity", 11890, 11902),
        Instrument("ORBX", "Orbital Biotech", "equity", 742, 746),
        Instrument("HLTD", "Halted Holdings", "equity", 1500, 1510, halted=True),
        Instrument("NOVA45C", "NOVA 45 call, next month", "option", 118, 124, multiplier=100),
    )
}


@dataclass
class Account:
    cash: int = 3_000_000
    positions: dict = field(default_factory=lambda: {"NOVA": 300, "KITE": 40})
    reserved: int = 0
    version: int = 1

    def snapshot(self) -> dict:
        d = asdict(self)
        d["positions"] = dict(self.positions)
        return d


@dataclass
class Market:
    """Quotes move only when asked, so every run of the demo is reproducible."""

    version: int = 1
    shift_bps: int = 0

    def quote(self, symbol: str) -> dict:
        i = INSTRUMENTS[symbol]
        move = lambda p: p + p * self.shift_bps // 10_000  # noqa: E731
        return {
            "symbol": symbol,
            "name": i.name,
            "kind": i.kind,
            "bid": move(i.bid),
            "ask": move(i.ask),
            "multiplier": i.multiplier,
            "halted": i.halted,
            "version": self.version,
        }

    def move(self, bps: int = 150) -> None:
        self.shift_bps += bps
        self.version += 1
