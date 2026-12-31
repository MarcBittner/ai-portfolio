"""The truck side. Run as a program, it speaks to the store over a socket and to the app over stdin/stdout.

A reading stays in the truck's memory until the store confirms it. When memory is full the oldest one
is pushed out. Each message carries the newest unconfirmed readings first.
"""

import json
import socket
import sys
from itertools import islice

from arrive.clock import CUT_TRUCK, TRUCKS

BATCH = 10


class Truck:
    def __init__(self, number: int, memory: int):
        self.number = number
        self.memory = memory
        self.made = 0
        self.unconfirmed: dict[int, None] = {}
        self.pushed_out: set[int] = set()

    def take(self) -> None:
        self.made += 1
        self.unconfirmed[self.made] = None
        if len(self.unconfirmed) > self.memory:
            oldest = next(iter(self.unconfirmed))
            del self.unconfirmed[oldest]
            self.pushed_out.add(oldest)

    def batch(self) -> list[int]:
        return list(islice(reversed(self.unconfirmed), BATCH))

    def confirm(self, seqs: list[int]) -> None:
        for seq in seqs:
            self.unconfirmed.pop(seq, None)


def main(port: int) -> None:
    link = socket.create_connection(("127.0.0.1", port))
    replies = link.makefile("r")
    runs: dict[str, list[Truck]] = {}

    def send(run: str, truck: Truck) -> list[int]:
        message = {"run": run, "truck": truck.number, "seqs": truck.batch()}
        link.sendall((json.dumps(message) + "\n").encode())
        # No confirmation is what a truck sees when one is lost on the way back.
        return json.loads(replies.readline())["confirmed"] or []

    for line in sys.stdin:
        command = json.loads(line)
        run = command["run"]
        if command["do"] == "new":
            runs[run] = [Truck(n, command["memory"]) for n in TRUCKS]
        elif command["do"] == "drop":
            runs.pop(run, None)
        answer: dict = {"known": run in runs}
        if run in runs:
            trucks = runs[run]
            if command["do"] == "tick":
                for truck in trucks:
                    truck.take()
                    if truck.number != CUT_TRUCK or command["link"]:
                        truck.confirm(send(run, truck))
            cut = next(t for t in trucks if t.number == CUT_TRUCK)
            answer["made"] = {t.number: t.made for t in trucks}
            answer["waiting"] = len(cut.unconfirmed)
            answer["pushed_out"] = sorted(cut.pushed_out)
        print(json.dumps(answer), flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]))
