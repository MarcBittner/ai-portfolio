"""Synthetic, fictional logistics picture: one depot, three forward positions, trucks and routes."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

UNIT_KG = {"water": 1000, "fuel": 850, "rations": 600, "medical": 300, "parts": 500}


@dataclass
class Position:
    id: str
    name: str
    priority: int
    needs: dict[str, int]
    needed_by_hour: int


@dataclass
class Route:
    id: str
    name: str
    to: str
    hours: int
    bridge_limit_kg: int
    risk: str
    open: bool = True


@dataclass
class Truck:
    id: str
    payload_kg: int
    empty_kg: int
    status: str = "ready"


@dataclass
class World:
    depot: dict[str, int]
    positions: dict[str, Position]
    routes: dict[str, Route]
    trucks: dict[str, Truck]
    version: int = 1
    changes: list[str] = field(default_factory=list)

    def public(self) -> dict:
        return {"version": self.version, "depot": self.depot, "unit_kg": UNIT_KG, "changes": self.changes,
                "positions": [asdict(p) for p in self.positions.values()],
                "routes": [asdict(r) for r in self.routes.values()],
                "trucks": [asdict(t) for t in self.trucks.values()]}

    def close_route(self, route_id: str) -> None:
        self.routes[route_id].open = False
        self.version += 1
        self.changes.append(f"{self.routes[route_id].name} closed")


def new_world() -> World:
    positions = [
        Position("AMBER", "Aid station Amber", 1, {"water": 6, "medical": 4}, 14),
        Position("BIRCH", "Site Birch", 2, {"fuel": 8, "rations": 4}, 30),
        Position("CEDAR", "Camp Cedar", 3, {"rations": 5, "parts": 3}, 48),
    ]
    routes = [
        Route("R-RIDGE", "Ridge road", "AMBER", 6, 16000, "high"),
        Route("R-RIVER", "River bridge road", "AMBER", 11, 30000, "low"),
        Route("R-VALLEY", "Valley road", "BIRCH", 9, 30000, "low"),
        Route("R-PASS", "North pass", "BIRCH", 16, 18000, "high"),
        Route("R-PLAIN", "Plain highway", "CEDAR", 12, 30000, "low"),
    ]
    trucks = [Truck(f"T-{n}", 10000, 14000) for n in (1, 2, 3, 4)] + [Truck(f"L-{n}", 5000, 9000) for n in (1, 2, 3, 4, 5)]
    trucks[3].status = "maintenance"
    return World(
        depot={"water": 12, "fuel": 14, "rations": 12, "medical": 6, "parts": 5},
        positions={p.id: p for p in positions},
        routes={r.id: r for r in routes},
        trucks={t.id: t for t in trucks},
    )
