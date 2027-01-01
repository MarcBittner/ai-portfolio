"""The receiver: takes RTP packets, hands on frames at their time, and moves from main to backup.

It joins the two feeds by the time code the source wrote before the ways part, never by the stamps.
"""

from dataclasses import dataclass

from . import picture, rtp, sim, timecode

TICK = sim.TICK_HZ
MIDNIGHT_INDEX = sim.START * 60000 // 1001  # number of the picture of 20:00:00, counted since midnight


@dataclass
class Frame:
    code: tuple
    stamp: int  # full 90 kHz ticks on the sender's idea of the common clock
    arrived: int  # full ticks on the receiver's clock
    data: bytes


def source_code(n: int) -> bytes:
    return timecode.from_index(MIDNIGHT_INDEX + n).pack()


def send(evening: sim.Evening, n: int, error_ms: float) -> list[bytes]:
    stamp = evening.stamp(n, error_ms)
    packets = rtp.video_packets(picture.render(n), stamp, n * 16)
    packets.append(rtp.side_packet(source_code(n), stamp, n))
    return packets


def receive(evening: sim.Evening, n: int, packets: list[bytes]) -> Frame:
    arrived = round((evening.tai_base + evening.arrival(n)) * TICK)
    *video, side = packets
    got = rtp.read_video(video)
    side_stamp, code = rtp.read_side(side)
    if side_stamp != got.stamp:
        raise ValueError("side data of another picture")
    c = timecode.unpack(code)
    return Frame((c.hh, c.mm, c.ss, c.ff, c.pair), rtp.unwrap(got.stamp, arrived), arrived, got.data)


def on_time(evening: sim.Evening, frame: Frame) -> bool:
    due = frame.stamp + round(evening.waiting_ms * TICK / 1000)
    return 0 <= due - frame.arrived <= evening.store_ms * TICK / 1000


def measured_ms(evening: sim.Evening, frames: list[Frame]) -> float:
    return sum(f.arrived - f.stamp for f in frames) * 1000 / TICK / len(frames) - evening.network_ms


def take_main(main: list[Frame], first_backup_code: tuple) -> list[Frame]:
    return [f for f in main if f.code < first_backup_code]


@dataclass
class Played:
    pictures: list[bytes]
    times: list[float]  # when each was handed on, in ticks

    def longest_gap_ms(self) -> float:
        return max(b - a for a, b in zip(self.times, self.times[1:], strict=False)) * 1000 / TICK


def join(evening: sim.Evening, on_screen: Frame, main: list[Frame], backup: list[Frame], at: int,
         walk: bool = True, by: str = "code") -> Played:
    """Main until the switch, backup from the first of its frames at or after `at`."""
    waiting = evening.waiting_ms * TICK / 1000
    first = next(f for f in backup if f.stamp >= at)
    before = [f for f in main if f.stamp < at] if by == "stamp" else take_main(main, first.code)
    before = [f for f in before if on_time(evening, f)]
    played = Played([on_screen.data], [on_screen.stamp + waiting])
    for f in before:
        played.pictures.append(f.data)
        played.times.append(f.stamp + waiting)
    # Backup starts at the delay main had, then walks back, so no picture is held much longer than usual.
    # With main already silent there is nothing to match.
    delay = waiting
    if walk and before and first.stamp - before[-1].stamp < TICK:
        delay = waiting - measured_ms(evening, before) * TICK / 1000
    step = evening.walk_ms_per_frame * TICK / 1000
    for f in backup[backup.index(first) :]:
        if f.arrived <= f.stamp + delay:
            played.pictures.append(f.data)
            played.times.append(f.stamp + delay)
        delay += max(-step, min(step, waiting - delay))
    return played
