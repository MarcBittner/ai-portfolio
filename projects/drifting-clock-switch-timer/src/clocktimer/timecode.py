"""Drop-frame time code for 59.94 pictures a second: 29.97 numbers, two pictures to a number."""

import struct
from dataclasses import dataclass


@dataclass(frozen=True)
class Timecode:
    hh: int
    mm: int
    ss: int
    ff: int
    pair: int

    def pack(self) -> bytes:
        return struct.pack("!5B", self.hh, self.mm, self.ss, self.ff, self.pair)


def unpack(data: bytes) -> Timecode:
    return Timecode(*struct.unpack("!5B", data))


def from_index(index: int) -> Timecode:
    """The code of the picture that is number `index` since midnight."""
    number, pair = divmod(index, 2)
    # Numbers 00 and 01 are skipped at each minute except every tenth, so the code keeps up with the clock.
    tens, rest = divmod(number, 17982)
    number += 18 * tens
    if rest >= 2:
        number += 2 * ((rest - 2) // 1798)
    return Timecode(number // 108000 % 24, number // 1800 % 60, number // 30 % 60, number % 30, pair)
