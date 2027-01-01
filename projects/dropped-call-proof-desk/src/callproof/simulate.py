"""Six invented calls through a small phone system: carrier, firewall, SBC, trunk to Amazon Connect, contact flow.

Every part follows its own rules and timers, and the two capture points write down what passes them. Nothing here
knows a verdict. The timers are those of RFC 3261 (T1 = 0.5 s, 64 x T1 = 32 s) and RFC 4028 (refresh at half time)."""

import ipaddress
import json
import random
import struct
from dataclasses import dataclass
from datetime import UTC, datetime

from .diagnose import Evidence
from .pcap import Writer
from .settings import CARRIER_RANGE, Settings

CARRIER, CARRIER_SECOND, CARRIER_MEDIA = "198.51.100.20", "198.51.100.21", "198.51.100.40"
PUBLIC, SBC, SBC_BACK = "203.0.113.10", "10.20.0.5", "10.20.1.5"
CLOUD = "192.0.2.30"
SKEW = 3.42  # the firewall clock runs ahead of the SBC clock
WAN, LAN = 0.018, 0.0006
NEVER = float("inf")
PPS = 50  # G.711 in 20 ms packets

assert ipaddress.ip_address(CARRIER_SECOND) in ipaddress.ip_network(CARRIER_RANGE)


@dataclass(frozen=True)
class Spec:
    id: str
    ticket: str
    title: str
    told: str
    line: str
    start: str
    caller: str
    dialled: str
    trunk: str
    spot: float  # where in the SBC audio range this call takes its ports
    calls_up: int  # calls on the carrier trunk at that minute
    talk: float  # seconds until the caller has finished
    audio: bool = True
    second_node: bool = False  # the carrier moves the call to its second address
    fault_at: float = NEVER
    lookup_fails: bool = False


CALLS = [
    Spec("refresh", "48211", "Long calls die after 15 minutes",
         "Third time today. We were going through a claim, then silence. The member called back angry.",
         "Member services", "2026-11-16T14:05:10", "+15550100142", "+15550109000", "Main", 0.82, 31, 1284.0,
         audio=False, second_node=True),
    Spec("lakeside", "48214", "Lakeside office: every call is cut at 32 seconds",
         "Since the office moved to our phone system on Saturday no call lasts longer than half a minute.",
         "Lakeside office", "2026-11-16T14:22:41", "+15550100177", "+15550109300", "Lakeside", 0.71, 34, 96.0),
    Spec("silent", "48219", "Agent hears nothing, provider gives up",
         "I can see the call and talk, but there is no sound from the other side. Happens on some calls only.",
         "Provider line", "2026-11-16T14:48:03", "+15550100123", "+15550109100", "Main", 0.28, 37, 21.0),
    Spec("cut", "48223", "Line went dead in the middle of a sentence",
         "The caller was talking and was gone. He says he did not hang up.",
         "Provider line", "2026-11-16T15:10:26", "+15550100165", "+15550109100", "Main", 0.93, 40, 88.0, fault_at=47.3),
    Spec("greeting", "48226", "Hung up on right after the greeting",
         "Members say the line answers, asks for the member number and then hangs up on them.",
         "Member services", "2026-11-16T15:31:55", "+15550100118", "+15550109000", "Main", 0.77, 44, 52.0,
         lookup_fails=True),
    Spec("choppy", "48230", "Voice breaks up around 11 o'clock",
         "Every other word is missing, only late in the morning. The carrier says its network is fine.",
         "Member services", "2026-11-16T16:02:18", "+15550100131", "+15550109000", "Main", 0.88, 60, 34.0),
]
BY_ID = {spec.id: spec for spec in CALLS}


def moment(text: str) -> float:
    return datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp()


def iso(t: float, parts: str = "milliseconds") -> str:
    return datetime.fromtimestamp(t, UTC).isoformat(timespec=parts).replace("+00:00", "Z")


class Firewall:
    def __init__(self, settings: Settings, calls_up: int, seed: int):
        self.allowed = settings.networks()
        self.ports = range(settings.fw_rtp_low, settings.fw_rtp_high + 1)
        self.limit, self.load = settings.udp_flood_pps, calls_up * PPS
        self.dice = random.Random(seed)
        self.log: dict[tuple, int] = {}

    def sip(self, t: float, src: str) -> bool:
        if any(ipaddress.ip_address(src) in network for network in self.allowed):
            return True
        self._note(t, "deny", f"{src}:5060", f"{PUBLIC}:5060", "sip-from-carrier, source not in list")
        return False

    def audio(self, t: float, port: int) -> bool:
        if port not in self.ports:
            self._note(t, "deny", f"{CARRIER_MEDIA}:30000", f"{PUBLIC}:{port}", "audio-from-carrier, port not in range")
            return False
        if self.load > self.limit and self.dice.random() > self.limit / self.load:
            self._note(t, "drop", f"{CARRIER_MEDIA}:30000", f"{PUBLIC}:{port}",
                       f"udp-flood, {self.load} packets a second from one source, limit {self.limit}")
            return False
        return True

    def _note(self, t: float, *what: str) -> None:
        key = (int(t // 10) * 10, *what)
        self.log.setdefault(key, 0)
        self.log[key] += 1

    def text(self) -> str:
        """One line for each ten seconds, as firewalls sum up repeated refusals."""
        return "".join(f'{iso(t + SKEW, "seconds")} fw1 action={action} proto=udp src={src} dst={dst} count={n} '
                       f'reason="{why}"\n' for (t, action, src, dst, why), n in sorted(self.log.items()))


class Wire:
    """Carries packets past the two capture points."""

    def __init__(self) -> None:
        self.outside, self.sbc = Writer(), Writer()

    def in_(self, t: float, src: str, sport: int, dport: int, data: bytes, passes: bool, size: int | None = None) -> None:
        self.outside.add(t + WAN + SKEW, src, sport, PUBLIC, dport, data, size)
        if passes:
            self.sbc.add(t + WAN + LAN, src, sport, SBC, dport, data, size)

    def out(self, t: float, dst: str, sport: int, dport: int, data: bytes, size: int | None = None) -> None:
        self.sbc.add(t, SBC, sport, dst, dport, data, size)
        self.outside.add(t + LAN + SKEW, PUBLIC, sport, dst, dport, data, size)


class Talker:
    """Writes the SIP messages of one dialog. `caller_at` and `called_at` are the hosts of its two ends."""

    def __init__(self, call_id: str, caller: str, dialled: str, caller_at: str, called_at: str):
        self.call_id = call_id
        self.caller = f"<sip:{caller}@{caller_at}>;tag={call_id[-6:].replace('.', '')}a"
        self.called = f"<sip:{dialled}@{called_at}>"
        self.to_caller, self.to_called = f"sip:{caller_at}:5060", f"sip:{dialled}@{called_at}:5060"

    def request(self, method: str, cseq: int, mark: str, via: str, extra: tuple = (), sdp: str = "", back: bool = False) -> bytes:
        """`back` is a request that the called side sends, so From and To change places."""
        tag = "" if method == "INVITE" and cseq == 1 else ";tag=b2b"
        ends = (self.called + tag, self.caller) if back else (self.caller, self.called + tag)
        target = self.to_caller if back else self.to_called
        return self._text(f"{method} {target} SIP/2.0", via, mark, ("Max-Forwards: 69",), ends, f"{cseq} {method}", extra, sdp)

    def reply(self, status: str, cseq: str, mark: str, via: str, extra: tuple = (), sdp: str = "", back: bool = False) -> bytes:
        tag = "" if status.startswith("100") else ";tag=b2b"
        ends = (self.called + tag, self.caller) if back else (self.caller, self.called + tag)
        return self._text(f"SIP/2.0 {status}", via, mark, (), ends, cseq, extra, sdp)

    def _text(self, start: str, via: str, mark: str, hops: tuple, ends: tuple, cseq: str, extra: tuple, sdp: str) -> bytes:
        kind = ("Content-Type: application/sdp",) if sdp else ()
        lines = (start, f"Via: SIP/2.0/UDP {via}:5060;branch=z9hG4bK{mark}", *hops, f"From: {ends[0]}", f"To: {ends[1]}",
                 f"Call-ID: {self.call_id}", f"CSeq: {cseq}", *extra, *kind, f"Content-Length: {len(sdp)}", "", "")
        return ("\r\n".join(lines) + sdp).encode()


def sdp(address: str, port: int) -> str:
    return (f"v=0\r\no=- 1 1 IN IP4 {address}\r\ns=-\r\nc=IN IP4 {address}\r\nt=0 0\r\nm=audio {port} RTP/AVP 0 101\r\n"
            "a=rtpmap:0 PCMU/8000\r\na=rtpmap:101 telephone-event/8000\r\na=ptime:20\r\n")


def resends(limit: float = 32.0, cap: float = NEVER) -> list[float]:
    """Moments of a resend: 0.5 s, then doubling, up to a cap between two sends."""
    at, step, out = 0.0, 0.5, [0.0]
    while at + step < limit:
        at += step
        out.append(at)
        step = min(step * 2, cap)
    return out


def run(spec: Spec, settings: Settings) -> Evidence:
    seed = int(spec.ticket)
    dice, wire = random.Random(seed), Wire()
    wall = Firewall(settings, spec.calls_up, seed + 1)
    zero = moment(spec.start)
    ident = f"{random.Random(seed + 2).getrandbits(48):012x}"
    port = settings.audio_port(spec.spot)
    far = Talker(f"{ident}@{CARRIER}", spec.caller, spec.dialled, CARRIER, PUBLIC)
    near = Talker(f"sbc-{ident[::-1]}@{SBC_BACK}", spec.caller, spec.dialled, SBC_BACK, CLOUD)
    timer = ("Supported: timer", "Session-Expires: 1800;refresher=uac")

    def from_carrier(t: float, src: str, data: bytes, cap: float = NEVER) -> float | None:
        """Send until it gets through or 32 s are over. Gives the arrival at the SBC."""
        for wait in resends(cap=cap):
            passes = wall.sip(t + wait, src)
            wire.in_(t + wait, src, 5060, 5060, data, passes)
            if passes:
                return t + wait + WAN + LAN
        return None

    def back(t: float, data: bytes, inbound: bool) -> None:
        ends = (CLOUD, SBC_BACK) if inbound else (SBC_BACK, CLOUD)
        wire.sbc.add(t, ends[0], 5060, ends[1], 5060, data)

    invite = far.request("INVITE", 1, "a1", CARRIER, (f"Contact: <sip:{CARRIER}:5060>", *timer), sdp(CARRIER_MEDIA, 30000))
    came = from_carrier(zero, CARRIER, invite)
    if came is None:
        return Evidence(wire.outside.bytes(), wire.sbc.bytes(), wall.text())

    wire.out(came + 0.002, CARRIER, 5060, 5060, far.reply("100 Trying", "1 INVITE", "a1", CARRIER))
    back(came + 0.05, near.request("INVITE", 1, "b1", SBC_BACK, (f"Contact: <sip:{PUBLIC}:5060>",), sdp(PUBLIC, port + 2)), False)
    back(came + 0.09, near.reply("100 Trying", "1 INVITE", "b1", SBC_BACK), True)
    back(came + 0.62, near.reply("180 Ringing", "1 INVITE", "b1", SBC_BACK), True)
    wire.out(came + 0.63, CARRIER, 5060, 5060, far.reply("180 Ringing", "1 INVITE", "a1", CARRIER))
    back(came + 1.8, near.reply("200 OK", "1 INVITE", "b1", SBC_BACK, (f"Contact: <sip:{CLOUD}:5060>",), sdp(CLOUD, 41000)), True)
    back(came + 1.81, near.request("ACK", 1, "b2", SBC_BACK), False)

    answer = came + 1.82
    private = spec.trunk == "Lakeside" and settings.sbc_contact == "private"
    contact = SBC if private else PUBLIC
    ok = far.reply("200 OK", "1 INVITE", "a1", CARRIER, (f"Contact: <sip:{contact}:5060>", "Require: timer", timer[1]), sdp(PUBLIC, port))
    acked = None
    for wait in resends(cap=4.0):
        wire.out(answer + wait, CARRIER, 5060, 5060, ok)
        if not private:  # an ACK to a private address is dropped by the first internet router
            sent = answer + wait + WAN + LAN + 0.001
            passes = wall.sip(sent, CARRIER)
            wire.in_(sent, CARRIER, 5060, 5060, far.request("ACK", 1, "a2", CARRIER), passes)
            if passes:
                acked = sent
                break

    # The contact flow: greeting for 5 s, then the member lookup with 8 s to answer.
    lookup = answer + 5.0
    decided = lookup + (8.0 if spec.lookup_fails else 0.4)
    flow_drop = decided + 0.1 if spec.lookup_fails and settings.flow_on_error == "disconnect" else NEVER
    hears = port in wall.ports
    node = CARRIER_SECOND if spec.second_node else CARRIER

    ends = {"caller": answer + spec.talk, "carrier": answer + spec.fault_at, "flow": flow_drop,
            "no ACK": answer + 32.0 if acked is None else NEVER,
            "no audio": NEVER if hears else answer + 30.0}
    refresh = answer + 900.0
    while refresh < min(ends.values()):
        mark = f"r{round(refresh - answer)}"
        cseq = round((refresh - answer) / 900) + 1
        got = from_carrier(refresh, node, far.request("INVITE", cseq, mark, node, (f"Contact: <sip:{node}:5060>", *timer),
                                                      sdp(CARRIER_MEDIA, 30000)))
        if got is None:
            ends["refresh"] = refresh + 32.0
            break
        wire.out(got + 0.004, node, 5060, 5060, far.reply("200 OK", f"{cseq} INVITE", mark, node,
                                                          (f"Contact: <sip:{PUBLIC}:5060>", "Require: timer", timer[1]),
                                                          sdp(PUBLIC, port)))
        wire.in_(got + 0.05, node, 5060, 5060, far.request("ACK", cseq, mark + "k", node), wall.sip(got + 0.05, node))
        refresh += 900.0

    why, end = min(ends.items(), key=lambda item: item[1])
    carrier_stops = sbc_stops = end
    if why in ("caller", "carrier", "refresh"):
        reason = {"caller": "Q.850;cause=16", "carrier": 'Q.850;cause=38;text="Network out of order"',
                  "refresh": 'SIP;cause=408;text="Session refresh timed out"'}[why]
        bye = far.request("BYE", 9, "z1", node, (f"Reason: {reason}",))
        got = from_carrier(end, node, bye, cap=4.0)
        if got is None:
            sbc_stops = end + 30.0
        else:
            wire.out(got + 0.002, node, 5060, 5060, far.reply("200 OK", "9 BYE", "z1", node))
            sbc_stops = got
            back(got + 0.01, near.request("BYE", 2, "b9", SBC_BACK, ("Reason: Q.850;cause=16",)), False)
            back(got + 0.05, near.reply("200 OK", "2 BYE", "b9", SBC_BACK), True)
    elif why == "flow":
        back(end, near.request("BYE", 1, "c9", CLOUD, ("Reason: Q.850;cause=16",), back=True), True)
        back(end + 0.003, near.reply("200 OK", "1 BYE", "c9", CLOUD, back=True), False)
    if why in ("flow", "no ACK", "no audio") or sbc_stops - end > 1:
        given = {"flow": "Q.850;cause=16", "no ACK": 'SIP;cause=408;text="No ACK received"'}
        reason = given.get(why, 'Q.850;cause=16;text="No audio from the other side for 30 s"')
        wire.out(sbc_stops + 0.01, CARRIER, 5060, 5060, far.request("BYE", 1, "y1", PUBLIC, (f"Reason: {reason}",), back=True))
        status = "481 Call/Transaction Does Not Exist" if sbc_stops > carrier_stops else "200 OK"
        sent = sbc_stops + 0.01 + LAN + WAN + 0.001
        wire.in_(sent, CARRIER, 5060, 5060, far.reply(status, "1 BYE", "y1", PUBLIC, back=True), wall.sip(sent, CARRIER))
        if why != "flow":
            back(sbc_stops + 0.02, near.request("BYE", 2, "b9", SBC_BACK, ("Reason: Q.850;cause=16",)), False)
            back(sbc_stops + 0.06, near.reply("200 OK", "2 BYE", "b9", SBC_BACK), True)

    if spec.audio:
        talk(wire, wall, dice, port, answer, carrier_stops, sbc_stops)
    elif not hears:
        for n in range(int((carrier_stops - answer) * PPS)):
            wall.audio(answer + n / PPS, port)
    return Evidence(wire.outside.bytes(), wire.sbc.bytes(), wall.text(),
                    record(spec, ident, came, answer, decided, sbc_stops, why), flow_log(spec, settings, ident, answer, lookup, decided))


def talk(wire: Wire, wall: Firewall, dice: random.Random, port: int, answer: float, in_end: float, out_end: float) -> None:
    """Audio both ways. The captures keep the 12-byte RTP header and not the voice."""
    head = struct.Struct(">BBHII")
    for n in range(int((in_end - answer - 0.06) * PPS)):
        t = answer + 0.06 + n / PPS + abs(dice.gauss(0, 0.0015))
        data = head.pack(0x80, 0, (9000 + n) & 0xFFFF, n * 160, 0x1A2B3C4D)
        wire.in_(t, CARRIER_MEDIA, 30000, port, data, wall.audio(t, port), 172)
    for n in range(int((out_end - answer - 0.02) * PPS)):
        data = head.pack(0x80, 0, (400 + n) & 0xFFFF, n * 160, 0x5E6F7081)
        wire.out(answer + 0.02 + n / PPS, CARRIER_MEDIA, port, 30000, data, 172)


INSTANCE = "arn:aws:connect:us-east-1:111122223333:instance/3f1d0c52-0000-4000-8000-000000000001"


def contact_id(ident: str) -> str:
    return f"{ident[:8]}-{ident[8:12]}-4000-8000-{ident}"


def record(spec: Spec, ident: str, came: float, answer: float, decided: float, ended: float, why: str) -> str:
    reached = why != "flow" and ended > decided + 3
    return json.dumps({
        "AWSAccountId": "111122223333", "Channel": "VOICE", "ContactId": contact_id(ident),
        "CustomerEndpoint": {"Address": spec.caller, "Type": "TELEPHONE_NUMBER"},
        "SystemEndpoint": {"Address": spec.dialled, "Type": "TELEPHONE_NUMBER"},
        "InitiationMethod": "INBOUND", "InitiationTimestamp": iso(came + 0.1, "seconds"),
        "ConnectedToSystemTimestamp": iso(answer, "seconds"), "DisconnectTimestamp": iso(ended, "seconds"),
        "DisconnectReason": "CONTACT_FLOW_DISCONNECT" if why == "flow" else "CUSTOMER_DISCONNECT",
        "Queue": {"Name": spec.line} if reached else None,
        "Agent": {"Username": "agent-07", "ConnectedToAgentTimestamp": iso(decided + 3, "seconds")} if reached else None,
        "InstanceARN": INSTANCE,
    }, indent=1)


def flow_log(spec: Spec, settings: Settings, ident: str, answer: float, lookup: float, decided: float) -> str:
    def line(t: float, kind: str, **more: object) -> str:
        return json.dumps({"ContactId": contact_id(ident), "ContactFlowId": f"{INSTANCE}/contact-flow/main",
                           "ContactFlowName": spec.line, "ContactFlowModuleType": kind, "Timestamp": iso(t), **more})

    call = {"FunctionArn": "arn:aws:lambda:us-east-1:111122223333:function:member-lookup", "TimeLimit": "8000"}
    lines = [line(answer, "PlayPrompt"), line(lookup, "InvokeExternalResource", Parameters=call)]
    if spec.lookup_fails:
        lines.append(line(decided, "InvokeExternalResource", Parameters=call, Results="The Lambda Function Returned An Error."))
    else:
        lines.append(line(decided, "InvokeExternalResource", Parameters=call, ExternalResults={"member": "found"}))
    if spec.lookup_fails and settings.flow_on_error == "disconnect":
        lines.append(line(decided + 0.1, "Disconnect"))
    else:
        lines.append(line(decided + 0.1, "TransferToQueue"))
    return "\n".join(lines) + "\n"
