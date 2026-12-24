"""One shared drawing: the order of edits, what is held back, and what a merge broke."""
import csv
import io
import re
import secrets

from .drawing import Invalid, apply, describe, sample, show
from .physics import measure, solve

MAX_REVISIONS = 300
MAX_BATCH = 50
MAX_EDITS = 2000
OP_ID = re.compile(r"^[A-Za-z0-9-]{6,40}$")


class Refused(Exception):
    pass


class Room:
    def __init__(self, key: str):
        self.key = key
        self.reset()

    def reset(self) -> None:
        self.epoch = secrets.token_hex(6)
        self.rev = 1
        self.doc = sample()
        self.solved = solve(self.doc)
        self.history = {1: self.doc}
        self.touched: dict[tuple[str, str], dict] = {}
        self.removed: dict[str, dict] = {}
        self.done: dict[str, str] = {}
        self.held: list[dict] = []
        self.log: list[dict] = []
        self.report: dict | None = None
        self.released: dict | None = None
        self.proposal: dict | None = None

    def view(self) -> dict:
        return {"epoch": self.epoch, "rev": self.rev, "doc": self.doc, "solved": self.solved,
                "held": self.held, "log": self.log[-8:][::-1], "report": self.report,
                "released": {k: self.released[k] for k in ("rev", "seat")} if self.released else None}

    # Landing edits

    def _clash_with(self, client: str, op: dict) -> dict | None:
        """The newer change by someone else that this edit was made without seeing."""
        key = op.get("key")
        if not isinstance(key, str):
            return None
        if key in self.removed and key not in self.doc["wires"]:
            gone = self.removed[key]
            return gone if op["kind"] == "set" and gone["client"] != client else None
        if op["kind"] == "remove":
            marks = [m for (k, f), m in self.touched.items() if k == key and f != "pos"]
        elif op["kind"] == "set" and op.get("field") != "pos" and isinstance(op.get("field"), str):
            marks = [m for m in [self.touched.get((key, op["field"]))] if m]
        else:
            return None
        newer = [m for m in marks if m["rev"] > op["base"] and m["client"] != client]
        return max(newer, key=lambda m: m["rev"]) if newer else None

    def _same(self, op: dict) -> bool:
        if op["kind"] != "set":
            return False
        table = self.doc["wires" if op.get("target") == "wire" else "nodes"]
        key, field = op.get("key"), op.get("field")
        return (isinstance(key, str) and isinstance(field, str) and key in table and field in table[key]
                and type(op.get("value")) in (int, float, str, type(None)) and table[key][field] == op.get("value"))

    def _write(self, client: str, seat: str, op: dict, rev: int) -> str:
        before = self.doc
        self.doc = apply(before, op)
        mark = {"rev": rev, "client": client, "seat": seat}
        if op["kind"] == "set":
            self.touched[(op["key"], op["field"])] = mark
        elif op["kind"] == "remove":
            self.removed[op["key"]] = {**mark, "wire": before["wires"][op["key"]]}
        elif op["kind"] == "restore":
            self.removed.pop(op["wire"]["id"], None)
            self.touched[(op["wire"]["id"], "restored")] = mark
        return describe(before if op["kind"] == "remove" else self.doc, op)

    def _commit(self, client: str, seat: str, texts: list[str]) -> None:
        self.rev += 1
        self.history[self.rev] = self.doc
        self.solved = solve(self.doc)
        self.log.append({"rev": self.rev, "seat": seat, "client": client, "text": "; ".join(texts)})
        self._refresh_held()

    def _room_left(self) -> None:
        if self.rev >= MAX_REVISIONS:
            raise Refused(f"This drawing has {MAX_REVISIONS} revisions, the demo's limit. Press Reset sample data")

    def land(self, client: str, seat: str, ops: list[dict]) -> dict[str, str]:
        """Merge a batch. Every edit ends as applied, held, or refused with a reason, and only once."""
        if len(ops) > MAX_BATCH:
            raise Refused(f"At most {MAX_BATCH} edits at a time")
        if len(self.done) > MAX_EDITS or len(self.held) > MAX_BATCH:
            raise Refused("This drawing has reached the demo's edit limit. Press Reset sample data")
        self._room_left()
        results, applied, texts, bases, held_now = {}, [], [], [], 0
        theirs = self.doc
        for op in ops:
            oid, base = op.get("id"), op.get("base")
            if not isinstance(oid, str) or not OP_ID.match(oid):
                raise Refused("An edit arrived without a usable id")
            if oid in self.done:
                results[oid] = self.done[oid]
                continue
            try:
                if type(base) is not int or not 1 <= base <= self.rev or op.get("kind") not in ("set", "add", "remove"):
                    raise Invalid("Unknown edit or revision")
                other = self._clash_with(client, op)
                if self._same(op) or (op["kind"] == "remove" and op.get("key") in self.removed
                                      and op["key"] not in self.doc["wires"]):
                    outcome = "applied"
                elif other:
                    self._hold(client, seat, op, other)
                    outcome, held_now = "held", held_now + 1
                else:
                    texts.append(self._write(client, seat, op, self.rev + 1))
                    applied.append(op)
                    outcome = "applied"
                bases.append(base)
            except (Invalid, TypeError) as e:
                outcome = f"refused: {e if isinstance(e, Invalid) else 'the edit is malformed'}"
            results[oid] = self.done[oid] = outcome
        if applied:
            self._commit(client, seat, texts)
        if bases:
            self._compare(client, seat, min(bases), theirs, applied, held_now)
        return results

    def _compare(self, client, seat, base, theirs, applied, held_now) -> None:
        """Solve each side alone and the merge, and name failures only the merge has."""
        others = [e for e in self.log if e["rev"] > base and e["client"] != client]
        if not others or not (applied or held_now):
            return
        mine = self.history[base]
        for op in applied:
            try:
                mine = apply(mine, op)
            except Invalid:
                continue
        versions = {"mine": mine, "theirs": theirs, "merged": self.doc}
        solved = {k: solve(d) for k, d in versions.items()}
        known = {f["key"] for k in ("mine", "theirs") for f in solved[k]["findings"]}
        rows = [{"key": f["key"], "label": f["label"], "rule": f["rule"], "limit": f["limit"], "text": f["text"],
                 **{k: measure(f, versions[k], solved[k]) for k in versions}}
                for f in solved["merged"]["findings"] if f["key"] not in known]
        self.report = {
            "status": "clash" if rows else "merged", "rev": self.rev, "base": base, "rows": rows,
            "seat": seat, "other": others[-1]["seat"], "held": held_now,
            "mine": [e["text"] for e in self.log if e["rev"] == self.rev] if applied else [],
            "theirs": [e["text"] for e in others],
        }

    # Held edits

    def _hold(self, client: str, seat: str, op: dict, other: dict) -> None:
        if op["kind"] == "set":
            wire_or_node = self.doc["wires"].get(op["key"]) or self.doc["nodes"].get(op["key"])
            trial = self.doc if wire_or_node else {**self.doc, "wires": {**self.doc["wires"], op["key"]: other["wire"]}}
            apply(trial, op)
        same = [h for h in self.held if h["client"] == client and h["op"]["key"] == op["key"]
                and h["op"].get("field") == op.get("field")]
        for h in same:
            self.held.remove(h)
        self.held.append({"id": op["id"], "client": client, "seat": seat, "other": other["seat"], "op": op,
                          "mine": op.get("value")})
        self._refresh_held()

    def _refresh_held(self) -> None:
        keep = []
        for h in self.held:
            op = h["op"]
            item = self.doc["wires"].get(op["key"]) or self.doc["nodes"].get(op["key"])
            if op["kind"] == "remove":
                if not item:
                    continue
                now = f"{item['awg']} AWG, {item['length']:g} m, {show('fuse', item['fuse'])}"
                h.update(kind="delete", label=item["label"], current=now, mine_text="delete it", current_text=now)
            elif not item:
                h.update(kind="gone", label=self.removed[op["key"]]["wire"]["label"], current=None,
                         mine_text=show(op["field"], op["value"]), current_text="deleted")
            elif item[op["field"]] == op["value"]:
                continue
            else:
                h.update(kind="value", label=item["label"], current=item[op["field"]],
                         mine_text=show(op["field"], op["value"]), current_text=show(op["field"], item[op["field"]]))
            keep.append(h)
        self.held = keep

    def resolve(self, client: str, seat: str, held_id: str, choice: str, seen) -> None:
        h = next((h for h in self.held if h["id"] == held_id), None)
        if not h:
            raise Refused("That held edit is already settled")
        if choice == "theirs":
            self.held.remove(h)
            return
        if choice != "mine":
            raise Refused("Choose one of the two values")
        if h["current"] != seen:
            raise Refused(f"{h['label']} changed again. Read the new value first")
        self._room_left()
        texts = []
        if h["kind"] == "gone":
            wire = self.removed[h["op"]["key"]]["wire"]
            texts.append(self._write(client, seat, {"kind": "restore", "wire": wire}, self.rev + 1))
        self.held.remove(h)
        texts.append(self._write(client, seat, h["op"], self.rev + 1))
        self._commit(client, seat, texts)

    # Fixes and release

    def apply_option(self, client: str, seat: str, rev: int, option_id: str) -> None:
        if rev != self.rev or not self.proposal or self.proposal["rev"] != rev:
            raise Refused("The drawing moved since this fix was tested. Find a fix again")
        option = next((o for o in self.proposal["options"] if o["id"] == option_id), None)
        if not option:
            raise Refused("No such fix")
        self._room_left()
        self._commit(client, seat, [self._write(client, seat, op, self.rev + 1) for op in option["ops"]])
        self.proposal = None

    def release(self, seat: str, rev: int) -> None:
        if rev != self.rev:
            raise Refused(f"The drawing moved to revision {self.rev} since you read it")
        if self.held:
            raise Refused(f"Settle every held edit first. {len(self.held)} waiting")
        if self.solved["findings"]:
            raise Refused(self.solved["findings"][0]["text"])
        self.released = {"rev": self.rev, "seat": seat, "csv": self._wire_list()}

    def _wire_list(self) -> str:
        out = io.StringIO()
        rows = csv.writer(out)
        rows.writerow(["revision", "wire", "from", "to", "awg", "length_m", "fuse_a", "bundle", "current_a", "wire_temp_c"])
        nodes = self.doc["nodes"]
        for k, w in self.doc["wires"].items():
            s = self.solved["wires"][k]
            rows.writerow([self.rev, w["label"], nodes[w["a"]]["label"], nodes[w["b"]]["label"], w["awg"], w["length"],
                           w["fuse"] or "", w["bundle"] or "", round(abs(s["amps"]), 2), s["temp"]])
        return out.getvalue()
