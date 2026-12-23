"""A simulated shift: order release, sorter routing and pack lanes exchanging events, one minute per tick."""

import copy
import random

from .bus import Bus
from .routing import Router

CARRIERS = ("Ground", "Air", "Freight")
LANES = {"D1": ("Ground", 9), "D2": ("Air", 6), "D3": ("Freight", 5), "D4": (None, 5)}
INDUCT_PER_MIN = 30
TRANSIT_MIN = 2
LANE_BUFFER = 30
SHIFT_START = 6 * 60
# id, cutoff (minutes after shift start), cartons per carrier
WAVES = (
    ("W101", 18, {"Ground": 90, "Air": 45, "Freight": 20}),
    ("W102", 32, {"Ground": 100, "Air": 90, "Freight": 30}),
    ("W103", 43, {"Ground": 80, "Air": 40, "Freight": 60}),
    ("W104", 59, {"Ground": 140, "Air": 60, "Freight": 40}),
    ("W105", 73, {"Ground": 110, "Air": 70, "Freight": 45}),
)


def hhmm(minute):
    total = SHIFT_START + round(minute)
    return f"{total // 60:02d}:{total % 60:02d}"


class Floor:
    def __init__(self, seed: int = 7, waves=WAVES, model=None):
        self.rng = random.Random(seed)
        self.model = model
        self.now = 0
        self.bus = Bus()
        self.flex: str | None = None
        self.policy = "cutoff"
        self.down: dict[str, int] = {}
        self.queue = {lane: [] for lane in LANES}
        self.packed_today = {lane: 0 for lane in LANES}
        self.recirculated = 0
        self.belt: list[tuple[int, str]] = []
        self.cartons: dict[str, tuple[str, str]] = {}
        self.waves = []
        self.telegram_seq = 0
        for wave_id, cutoff, mix in waves:
            codes = [(f"{wave_id}-{c[0]}{i:03d}", c) for c in CARRIERS for i in range(mix.get(c, 0))]
            self.rng.shuffle(codes)
            for code, carrier in codes:
                self.cartons[code] = (wave_id, carrier)
            self.waves.append({
                "id": wave_id, "cutoff": cutoff, "total": len(codes), "unreleased": [c for c, _ in codes],
                "remaining": {c: mix.get(c, 0) for c in CARRIERS}, "finished": None,
            })
        self.router = Router(
            carrier_of=lambda code: self.cartons.get(code, (None, None))[1],
            lanes_for=self.lanes_for,
            has_room=lambda lane: lane not in self.down and len(self.queue[lane]) < LANE_BUFFER,
        )
        self.bus.subscribe("carton.inducted", lambda d: self.belt.append((self.now + TRANSIT_MIN, d["barcode"])))
        self.bus.subscribe("sorter.divert", lambda d: self.queue[d["lane"]].append(d["barcode"]))
        self.bus.subscribe("carton.packed", self._on_packed)

    def lanes_for(self, carrier):
        lanes = [lane for lane, (c, _) in LANES.items() if c == carrier]
        return lanes + (["D4"] if self.flex == carrier else [])

    def release_order(self):
        if self.policy == "cutoff":
            return sorted(self.waves, key=lambda w: w["cutoff"])
        # "largest": the habit of keeping the belt full by dropping the biggest wave first.
        return sorted(self.waves, key=lambda w: -w["total"])

    def publish(self, topic, service, data):
        self.bus.publish(topic, service, hhmm(self.now), data)

    def _on_packed(self, data):
        wave_id, carrier = self.cartons[data["barcode"]]
        wave = next(w for w in self.waves if w["id"] == wave_id)
        wave["remaining"][carrier] -= 1
        if not any(wave["remaining"].values()):
            wave["finished"] = self.now
            self.publish("wave.completed", "order-release", {"wave": wave_id, "late": self.now > wave["cutoff"]})

    def _induct(self):
        """Release to capacity: a carton goes on the belt only if a working lane for its carrier has room for it."""
        room = {}
        for carrier in CARRIERS:
            in_flight = sum(self.cartons[code][1] == carrier for _, code in self.belt)
            in_flight += sum(self.cartons[code][1] == carrier for queue in self.queue.values() for code in queue)
            room[carrier] = LANE_BUFFER * sum(lane not in self.down for lane in self.lanes_for(carrier)) - in_flight
        budget = INDUCT_PER_MIN
        for wave in self.release_order():
            held = []
            for code in wave["unreleased"]:
                carrier = self.cartons[code][1]
                if budget and room[carrier] > 0:
                    budget -= 1
                    room[carrier] -= 1
                    self.publish("carton.inducted", "order-release", {"barcode": code})
                else:
                    held.append(code)
            wave["unreleased"] = held

    def _sort(self):
        due = [code for at, code in self.belt if at <= self.now]
        self.belt = [(at, code) for at, code in self.belt if at > self.now]
        for code in due:
            self.telegram_seq += 1
            result = self.router.route(f"SCAN|SC01|{self.telegram_seq}|{code}")
            if result["command"]:
                self.publish("sorter.divert", "wcs-routing", {"lane": result["lane"], "barcode": code})
            else:
                self.recirculated += 1
                self.belt.append((self.now + TRANSIT_MIN, code))
                self.publish("sorter.recirculate", "wcs-routing", {"barcode": code, "reason": result["reason"]})

    def _pack(self):
        for lane, (_, rate) in LANES.items():
            # Packers vary minute to minute, which is why a finish time is a prediction and not arithmetic.
            made = max(0, rate + self.rng.choice((-2, -1, -1, 0, 0, 1)))
            if lane in self.down:
                continue
            for _ in range(min(made, len(self.queue[lane]))):
                self.packed_today[lane] += 1
                self.publish("carton.packed", "pack-station", {"lane": lane, "barcode": self.queue[lane].pop(0)})

    def tick(self, minutes=1):
        for _ in range(minutes):
            if self.done():
                return
            self.now += 1
            for lane, until in list(self.down.items()):
                if self.now >= until:
                    del self.down[lane]
                    self.publish("lane.cleared", "plc-gateway", {"lane": lane})
            self._induct()
            self._sort()
            self._pack()

    def done(self):
        return all(w["finished"] is not None for w in self.waves)

    def jam(self, lane, minutes):
        self.down[lane] = self.now + minutes
        self.publish("lane.jammed", "plc-gateway", {"lane": lane, "minutes": minutes})

    def set_flex(self, carrier):
        self.flex = carrier
        self.publish("lane.assigned", "wcs-routing", {"lane": "D4", "carrier": carrier or "off"})

    def set_policy(self, policy):
        self.policy = policy
        self.publish("release.policy", "order-release", {"policy": policy})

    def features(self):
        """Per open wave: minutes the slowest carrier lane needs, and minutes to get it all onto the belt."""
        out, ahead, unreleased = {}, {c: 0 for c in CARRIERS}, 0
        for wave in self.release_order():
            if wave["finished"] is not None:
                continue
            unreleased += len(wave["unreleased"])
            slowest = 0.0
            for carrier in CARRIERS:
                ahead[carrier] += wave["remaining"][carrier]
                if not wave["remaining"][carrier]:
                    continue
                lanes = self.lanes_for(carrier)
                rate = sum(LANES[lane][1] for lane in lanes)
                lost = sum(LANES[lane][1] * (self.down[lane] - self.now) for lane in lanes if lane in self.down)
                slowest = max(slowest, (ahead[carrier] + lost) / rate)
            out[wave["id"]] = (slowest, unreleased / INDUCT_PER_MIN)
        return out

    def predictions(self):
        return {w: self.now + max(1.0, self.model.predict(f)) for w, f in self.features().items()}

    def what_if(self):
        """Predicted total lateness for each change the supervisor could make now."""
        options = [("Release earliest cutoff first", "policy", "cutoff")]
        options += [(f"Open flex lane D4 for {c}", "flex", c) for c in CARRIERS]
        base = self._lateness()
        ranked = []
        for label, attr, value in options:
            if getattr(self, attr) == value:
                continue
            trial = copy.copy(self)
            setattr(trial, attr, value)
            late = trial._lateness()
            if late < base - 0.5:
                ranked.append({"label": label, "action": attr, "value": value, "saves_min": round(base - late)})
        return sorted(ranked, key=lambda r: -r["saves_min"])[:2]

    def _lateness(self):
        predicted = self.predictions()
        return sum(max(0.0, predicted[w["id"]] - w["cutoff"]) for w in self.waves if w["id"] in predicted)

    def snapshot(self):
        predicted = self.predictions()
        waves = []
        for wave in self.waves:
            finished = wave["finished"]
            at = finished if finished is not None else predicted[wave["id"]]
            late = at - wave["cutoff"]
            status = ("Shipped late" if late > 0 else "Shipped") if finished is not None else (
                "Will miss" if late > 0 else "Tight" if late > -4 else "On time")
            waves.append({
                "id": wave["id"], "cutoff": hhmm(wave["cutoff"]), "total": wave["total"],
                "left": sum(wave["remaining"].values()), "by_carrier": wave["remaining"],
                "finish": hhmm(at), "margin_min": round(-late), "status": status, "done": finished is not None,
            })
        lanes = [{
            "id": lane, "carrier": carrier or self.flex, "flex": carrier is None, "rate": rate,
            "queued": len(self.queue[lane]), "buffer": LANE_BUFFER, "packed": self.packed_today[lane],
            "down_min": max(0, self.down[lane] - self.now) if lane in self.down else 0,
        } for lane, (carrier, rate) in LANES.items()]
        return {
            "clock": hhmm(self.now), "waves": waves, "lanes": lanes, "policy": self.policy, "flex": self.flex,
            "recirculated": self.recirculated, "on_belt": len(self.belt), "done": self.done(),
            "advice": self.what_if(), "events": list(self.bus.log)[::-1][:40],
        }
