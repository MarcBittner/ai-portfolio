# The main feed's clock is drifting. When do we switch to backup?

A live match sends its picture through two devices, main and backup. At 8:02 PM main loses the
studio's shared clock and runs on its own. At 8:12 PM you pick when to switch: now, at the next
break or at half time. One press switches and counts the frames that come out.

Live: https://drifting-clock-switch.demo.tanglement.ai

The match, the two teams, the devices and all figures are made up. Only the picture is counted,
not the sound.

## Why a slipping clock breaks the picture

Worked by hand with the made-up numbers in `src/clocktimer/assumptions.toml`, which were written
before the first run and not changed afterwards.

The receiver hands a frame on 20 ms after the time stamped on it, by its own correct clock. A frame
needs about 1 ms to arrive, give or take 0.2 ms.

- Main's clock runs slow: its stamps fall behind, so each frame is due earlier. There is room for
  20 - 1 = 19 ms, and the first frames are late at 18.8 ms.
- Main's clock runs fast: frames must be held longer. The store holds 40 ms, so there is room for
  40 - 19 = 21 ms.

The clock starts 11.5 millionths of a second per second slow and gets 0.03 worse each minute. After
`t` seconds the error in ms is `(11.5 t + 0.00025 t²) / 1000`. It reaches 18.8 ms after 1,580
seconds, about 26 minutes: 8:28 PM, which is what the run shows.

A frame lasts 16.68 ms. After about 12 minutes the error is more than half of that, and joining main
and backup by their stamps would pick the neighbour frame.

## What the page does

- The receiver measures the error: arrival time minus stamp, minus the usual way, averaged over 10
  seconds of frames. Main cannot measure it, because it lost the clock it would compare with.
- The forecast is a range, not a line, and uses only readings taken before the moment shown.
- Before switching, four things are checked on the backup: it has the shared clock, no frame of the
  last 10 seconds is missing, its time code is the same source, and it did not lose the clock in the
  same second as main.
- Main and backup are joined by the time code the source writes before the two ways part.
- Main's frames were due too early, so the receiver starts backup at main's delay and walks back to
  20 ms by at most 0.1 ms per frame.
- A separate counter reads only the numbers burned into the pictures that came out.
- The order to switch is a `PATCH` in the form of NMOS IS-05 to the demo's own receiver, checked
  against the published schema.

## What is real and what is not

- Real: RTP packets of uncompressed video (96 by 54 pixels) are built and read back for the 8
  seconds around the switch and for the backup's last 10 seconds.
- Calculated: the rest of the evening, frame by frame.
- Simplified: the packet that carries the time code uses a short form of this demo's own, not
  RFC 8331.
- Not here: no camera, network switch, clock device or bought product. The clock rate, waiting time
  and store are assumptions, not figures for any product. No conformance to any standard is claimed.
- IS-05 switches by time and promises no frame. A bought device has to be tried for this.

## How often the switching rules get it wrong

200 made-up evenings, 40 of each kind (slow clock, fast clock, clock back within five minutes, both
devices on the failed clock, healthy clock with jittery readings). The true error is written down
before any forecast. The rules are chosen on the first 100 and scored on the other 100. The run is
made when the image is built, and the page shows its date and counts two mistakes apart: frames lost
although a clean switch was possible, and a switch called without need.

## Sources

Opened on 2027-01-01.

- [SMPTE ST 2110-10:2022](https://pub.smpte.org/pub/st2110-10/st2110-10-2022.pdf), 7.8: at time now
  a receiver rebuilds the packet stamped now minus the link offset delay, and that packet must have
  arrived by then. 7.9: which stamp a signal made from another signal carries.
- [SMPTE ST 2022-7:2019](https://pub.smpte.org/pub/st2022-7/st2022-7-2019.pdf), 6: both network
  copies of a packet are identical, so a wrong stamp is in both.
- [EBU Tech 3371](https://tech.ebu.ch/docs/tech/tech3371.pdf), II.1: a device shows no disturbance
  when the clock is gone for up to 5 minutes, comes back without a glitch and reports its clock state.
- [NMOS IS-05 behaviour](https://specs.amwa.tv/is-05/v1.1.2/Behaviour/): scheduled activation is not
  meant for times far ahead, and the client should check afterwards. The
  [schemas](https://github.com/AMWA-TV/is-05/tree/v1.1.x/APIs/schemas) are copied unchanged.
- [NMOS BCP-008-02](https://raw.githubusercontent.com/AMWA-TV/bcp-008-02/v1.0.x/docs/Overview.md):
  how a sender reports whether it is synchronised, the alarm that was missing.
- [RFC 4175](https://www.rfc-editor.org/rfc/rfc4175.txt): video in RTP; all packets of a frame carry
  the same stamp.
- [Google, postmortem culture](https://sre.google/sre-book/postmortem-culture/): impact, cause and
  follow-up, without blame.

## Run it

```
pip install -e '.[dev]'
python -m clocktimer.evenings
python -m clocktimer          # http://localhost:8080
pytest && ruff check .
```
