"""Name the owner of a failed call, from the evidence alone.

The rules read captures and logs. They know nothing of the simulator or of the settings on the screen.
Where the files do not decide between two owners, the verdict stays open and names the file that would."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from functools import cached_property

from .calls import Call, Dialog, Event, Scene, audio, build
from .capture import Stream, View, read_view
from .codes import Q850, Q850_NORMAL, SIP
from .logs import Refusal, flow_error, read_contacts, read_firewall, read_flow, when
from .sip import is_private

LOSS_LIMIT = 1.0  # percent; above this G.711 speech starts to break up
CLOCK_SLACK = 10.0  # the log and record clocks are not measured against the SBC
OWNERS = {"carrier": "The carrier", "firewall": "Our firewall", "sbc": "Our SBC", "flow": "Our contact flow",
          "connect": "Amazon Connect", "unknown": "Not proven yet", "none": "Nobody"}

NEED_OUTSIDE = "A capture from outside the firewall, taken while the call fails."
NEED_SBC = "A capture from the SBC, taken while the call fails."
NEED_AUDIO = {"outside": "A capture from outside the firewall that also holds the audio (RTP), not only SIP.",
              "sbc": "A capture from the SBC that also holds the audio (RTP), not only SIP."}
NEED_RECORD = "The Amazon Connect contact record of this call."
NEED_FLOW = "The contact flow log of this call."

CAUSES = {"ack_private_contact", "ack_blocked", "ack_never_sent", "ack_missing", "request_blocked", "refresh_missing",
          "refresh_never_sent", "refresh_not_sent", "request_unanswered", "audio_blocked", "audio_private_address", "audio_never_sent", "audio_missing"}
ENDINGS = {"carrier_cut", "sbc_ended", "connect_side_ended"}


@dataclass
class Evidence:
    outside: bytes | None = None
    sbc: bytes | None = None
    firewall: str = ""
    contacts: str = ""
    flow: str = ""


@dataclass
class Finding:
    rule: str
    owner: str
    status: str  # proven, likely, open or clean
    title: str
    why: list[str]
    fix: str
    need: list[str] = field(default_factory=list)
    mark: list[str] = field(default_factory=list)  # ids of ladder rows
    header: str = ""
    proposal: dict = field(default_factory=dict)


def times(n: int) -> str:
    return "once" if n == 1 else f"{n:,} times"


def minutes(seconds: float) -> str:
    if seconds < 120:
        return f"{seconds:.0f} s"
    whole = round(seconds)
    return f"{whole // 60} min" + (f" {whole % 60} s" if whole % 60 else "")


def diagnose(evidence: Evidence, ours: frozenset[str] = frozenset(), skipped: dict | None = None) -> list[dict]:
    outside = read_view(evidence.outside) if evidence.outside is not None else None
    sbc = read_view(evidence.sbc) if evidence.sbc is not None else None
    if skipped is not None:
        skipped.update({name: view.skipped for name, view in (("outside", outside), ("sbc", sbc)) if view})
    scene = build(outside, sbc, ours)
    firewall = read_firewall(evidence.firewall)
    contacts = read_contacts(evidence.contacts)
    flow = read_flow(evidence.flow)
    return [Case(scene, call, firewall, contacts, flow, bool(evidence.firewall)).report() for call in scene.calls]


class Case:
    def __init__(self, scene: Scene, call: Call, firewall: list[Refusal], contacts: list[dict], flow: list[dict],
                 has_firewall: bool):
        self.scene, self.leg, self.behind = scene, call.carrier, call.connect
        self.contacts, self.flow, self.has_firewall = contacts, flow, has_firewall
        self.both = self.leg.at_outside and self.leg.at_sbc
        self.refusals = [r for r in firewall if self.start - CLOCK_SLACK <= r.t + scene.offset <= self.end + 40]

    # Facts ---------------------------------------------------------------------------

    @cached_property
    def start(self) -> float:
        return self.leg.events[0].t

    @cached_property
    def answer(self) -> Event | None:
        final = self.leg.final
        return final if final and final.message.status < 300 else None

    @cached_property
    def byes(self) -> list[tuple[Event, str]]:
        found = [(e, "carrier" if e.inbound else "us") for e in self.leg.find("BYE")]
        if self.behind:
            found += [(e, "connect") for e in self.behind.find("BYE", inbound=True)]
        return sorted(found, key=lambda pair: pair[0].t)

    @cached_property
    def end(self) -> float:
        return self.byes[0][0].t if self.byes else self.leg.events[-1].t

    @property
    def caller_ended(self) -> bool:
        if not self.byes or self.byes[0][1] != "carrier":
            return False
        reason = self.byes[0][0].message.reason
        return not reason or not _abnormal(reason)

    @property
    def gave_up_on_us(self) -> bool:
        """The carrier's hang-up says that it waited for an answer of ours."""
        reason = self.byes[0][0].message.reason if self.byes else None
        return bool(reason and reason[:2] == ("SIP", 408))

    @cached_property
    def sound(self) -> dict[str, dict[str, list[Stream]]]:
        empty: dict[str, dict[str, list[Stream]]] = {"in": {}, "out": {}}
        return audio(self.scene, self.leg, self.answer.t, self.end) if self.answer else empty

    def heard(self, way: str, point: str) -> int | None:
        """Audio packets, or None when that point was not captured."""
        streams = self.sound[way].get(point)
        return None if streams is None else sum(s.received for s in streams)

    def loss(self, way: str, point: str) -> float | None:
        streams = self.sound[way].get(point)
        if not streams:
            return None
        expected = sum(s.expected for s in streams)
        return round(100 * (expected - sum(s.received for s in streams)) / expected, 1)

    @cached_property
    def has_audio(self) -> bool:
        return any(streams for way in self.sound.values() for streams in way.values())

    @property
    def deaf(self) -> list[str]:
        """Capture points that hold the call's messages and no audio, while the other point has audio."""
        seen = {"outside": self.leg.at_outside, "sbc": self.leg.at_sbc}
        return [p for p, there in seen.items() if there and self.has_audio and self.heard("in", p) is None]

    def need_audio(self, point: str) -> str:
        whole = NEED_OUTSIDE if point == "outside" else NEED_SBC
        return NEED_AUDIO[point] if point in self.deaf else whole

    @cached_property
    def record(self) -> dict | None:
        caller = _digits(self.leg.invite.message.number("from")) if self.leg.invite else ""
        fits = []
        for item in self.contacts:
            endpoint = item.get("CustomerEndpoint")
            number = _digits(str(endpoint.get("Address", ""))) if isinstance(endpoint, dict) else ""
            began = when(item.get("InitiationTimestamp"))
            if began is not None and number and number == caller and abs(began - self.start) <= CLOCK_SLACK:
                fits.append((abs(began - self.start), item))
        return min(fits, key=lambda fit: fit[0])[1] if fits else None

    @cached_property
    def our_media(self) -> Event | None:
        return next((e for e in self.leg.events if not e.inbound and e.message.media), None)

    def refused(self, port: int, src: str = "") -> list[Refusal]:
        return [r for r in self.refusals if r.dport == port and (not src or r.src == src) and "flood" not in r.reason.lower()]

    # Rules ---------------------------------------------------------------------------

    def report(self) -> dict:
        rules = (self.never_connected, self.no_ack, self.blocked_request, self.no_refresh, self.silent_side,
                 self.cut_by_carrier, self.ended_behind_sbc, self.choppy)
        found = [f for rule in rules if (f := rule())]
        if any(f.rule in CAUSES for f in found):
            # How a broken call then ended is a consequence. A cut with a network cause of its own is not.
            found = [f for f in found if f.rule not in ENDINGS or (f.rule == "carrier_cut" and not self.gave_up_on_us)]
        found.sort(key=lambda f: f.status in ("open", "clean"))
        main = found[0] if found else self.normal_end()
        return {
            "call_id": self.leg.call_id,
            "caller": self.leg.invite.message.number("from") if self.leg.invite else "",
            "dialled": self.leg.invite.message.number("to") if self.leg.invite else "",
            "started": stamp(self.start),
            "ended": stamp(self.end),
            "duration": round(self.end - self.answer.t, 1) if self.answer else None,
            "contact_id": self.record["ContactId"] if self.record else "",
            "verdict": {"rule": main.rule, "owner": main.owner, "owner_name": OWNERS[main.owner], "status": main.status,
                        "title": main.title, "why": main.why, "fix": main.fix, "need": main.need, "mark": main.mark,
                        "header": main.header},
            "also": [f.title for f in found[1:] if f.status != "clean"],
            "proposal": main.proposal,
            "says": self.says(),
            "checks": self.checks(),
            "audio": {way: {p: {"packets": self.heard(way, p), "loss": self.loss(way, p),
                                "jitter": round(max((s.jitter_ms for s in streams), default=0), 1)}
                            for p, streams in points.items()} for way, points in self.sound.items()},
            "ladder": self.ladder(),
            "refusals": [r.line for r in self.refusals[:8]],
            "clock": {"offset": round(self.scene.offset, 2), "sure": self.scene.offset_sure} if self.both else None,
            "seen": {"outside": self.leg.at_outside, "sbc": self.leg.at_sbc},
        }

    def never_connected(self) -> Finding | None:
        d, final = self.leg, self.leg.final
        if not d.invite or self.answer:
            return None
        sends = d.find("INVITE", cseq=d.invite.message.cseq)
        if d.find("CANCEL") and (not final or final.message.status == 487):
            return Finding("caller_gave_up", "none", "clean", "The caller gave up before anyone answered",
                           [f"The caller cancelled {minutes(d.find('CANCEL')[0].t - d.invite.t)} after dialling."],
                           "No fault to repair. If many callers do this, look at how long the phone rings.")
        if final and final.message.status >= 400:
            code = final.message.status
            words = SIP.get(code, "no further detail in the message")
            behind = self.behind.final if self.behind else None
            if behind and behind.inbound and behind.message.status >= 400:
                code = behind.message.status
                return Finding("refused_behind", "connect", "proven", "The Amazon Connect side refused the call",
                               [f"It answered our SBC with {code}: {SIP.get(code, words)}.",
                                "Our SBC only passed the refusal on to the carrier."],
                               "Check the number on the trunk to Amazon Connect, then send its provider the Call-ID.",
                               mark=[_row(self.behind, behind)])
            owner = "carrier" if final.inbound else "sbc"
            name = "The carrier" if final.inbound else "Our SBC"
            return Finding("refused", owner, "proven", f"{name} refused the call: {final.message.label}",
                           [f"{code} means {words}."],
                           "Send the carrier the Call-ID and the code." if final.inbound
                           else "Correct the SBC route or codec list for the dialled number.", mark=[_row(d, final)])
        if d.invite.inbound and d.at_outside and self.scene.sbc is not None and not d.at_sbc:
            covered = any(self.scene.sbc_covers(e.t) for e in sends)
            return Finding("request_blocked", "firewall", "proven" if covered else "likely",
                           f"Our firewall kept the call out, {times(len(sends))}",
                           [(f"The carrier's INVITE came to the outside of our firewall {times(len(sends))}. "
                            "The SBC capture does not hold it."), *self.quote(d.invite.message.src, 5060)],
                           f"Let {d.invite.message.src} reach the SIP port of the SBC.",
                           [] if covered else ["An SBC capture that was running at that time. This one has no packet then."],
                           [_row(d, e) for e in sends], proposal={"fw_sip_sources": d.invite.message.src})
        return Finding("no_answer", "unknown", "open", "Nobody answered this call in the capture",
                       ["The files hold the INVITE and no final answer."], "Nothing to change yet.",
                       [NEED_OUTSIDE if not d.at_outside else NEED_SBC if not d.at_sbc else
                        "A longer capture that holds the end of the call."])

    def no_ack(self) -> Finding | None:
        if not self.answer:
            return None
        d, ok = self.leg, self.answer
        resends = [e for e in d.find("INVITE", ok.message.status) if e.message.key == ok.message.key]
        acks = [e for e in d.find("ACK", cseq=ok.message.cseq)]
        if len(resends) < 4:
            return None
        marks = [_row(d, e) for e in resends]
        held = f"Without an ACK the sender of the answer must give up after 32 s. This call lasted {self.lasted()}."
        if ok.inbound:
            sent = f"The carrier repeated its 200 OK {times(len(resends))}, so our ACK did not reach it."
            if not acks:
                return Finding("ack_not_sent_by_us", "sbc", "proven" if d.at_sbc else "likely", "Our SBC never sent the ACK",
                               [sent, held], "Check the SBC route to the address in the carrier's Contact header.",
                               mark=marks)
            if self.both and not any(e.outside for e in acks):
                return Finding("ack_blocked", "firewall", "proven", "Our firewall stopped our ACK",
                               [sent, "The ACK is in the SBC capture and not in the outside capture.", held],
                               "Let the SBC reach the address in the carrier's Contact header.", mark=marks)
            return Finding("ack_lost_far", "carrier", "proven" if self.both else "likely", "The carrier lost our ACK",
                           [sent, "Our ACK left through the outside of the firewall." if self.both else "Our SBC sent it.",
                            held], "Send the carrier the Call-ID and the time of the ACK.",
                           [] if self.both else [NEED_OUTSIDE], marks)
        if any(e.sbc for e in acks) or (acks and not d.at_sbc):
            return None
        told = f"Our SBC sent its answer, 200 OK, {times(len(resends))} and never got the ACK."
        contact = ok.message.contact_host
        if acks:
            return Finding("ack_blocked", "firewall", "proven", "Our firewall stopped the carrier's ACK",
                           [told, "The ACK is in the outside capture and not in the SBC capture.", held],
                           f"Let {acks[0].message.src} reach the SIP port of the SBC.", mark=marks,
                           proposal={"fw_sip_sources": acks[0].message.src})
        if is_private(contact) and not is_private(d.far):
            return Finding(
                "ack_private_contact", "sbc", "proven" if d.at_outside else "likely",
                "Our SBC gave the carrier an address it cannot reach",
                [told, (f"The answer says: Contact {contact}. That is a private address. The carrier sends its ACK there, "
                       "and the internet drops it."), held,
                 *(["No ACK came to the outside of our firewall either, so the firewall is not the cause."]
                   if d.at_outside else [])],
                "Put the public address in the Contact header on this trunk of the SBC.",
                [] if d.at_outside else [NEED_OUTSIDE + " It rules out the firewall."], marks, "Contact",
                {"sbc_contact": "public"})
        if d.at_outside:
            return Finding("ack_never_sent", "carrier", "proven", "The carrier never sent its ACK",
                           [told, "No ACK came to the outside of our firewall.",
                            f"The Contact in our answer, {contact or 'none'}, is not a private address.", held],
                           "Send the carrier the Call-ID and ask where its ACK went.", mark=marks)
        return Finding("ack_missing", "unknown", "open", "The ACK is missing: carrier or firewall",
                       [told, held, ("From the SBC alone nobody can tell if the carrier did not send it or the "
                                    "firewall dropped it.")],
                       "Change nothing yet.", [NEED_OUTSIDE], marks)

    def unanswered(self) -> Finding | None:
        """Only the outside was captured: the carrier asks again and again and nothing comes back."""
        d = self.leg
        for e in d.events:
            m = e.message
            sends = [x for x in d.find(m.method) if x.message.key == m.key] if e.inbound and not m.status else []
            if len(sends) < 4 or m.method == "ACK" or d.find(m.method, range(100, 700), inbound=False, cseq=m.cseq):
                continue
            into = f", {minutes(sends[0].t - self.answer.t)} into the call" if self.answer else ""
            log = self.quote(m.src, 5060)
            return Finding("request_unanswered", "firewall" if log else "unknown", "likely" if log else "open",
                           "Our firewall probably refused the carrier" if log
                           else "We did not answer the carrier: firewall or SBC",
                           [f"The carrier sent {m.method} {times(len(sends))}{into}, and no answer came out.",
                            *(log or ["From outside alone nobody can tell if the firewall dropped it or the SBC ignored it."])],
                           f"Let {m.src} reach the SIP port of the SBC, once it is proven." if log else "Change nothing yet.",
                           [NEED_SBC, *([] if self.has_firewall else ["The firewall log of that time."])],
                           [_row(d, x) for x in sends], proposal={"fw_sip_sources": m.src} if log else {})
        return None

    def blocked_request(self) -> Finding | None:
        if not self.both:
            return None if self.leg.at_sbc else self.unanswered()
        d = self.leg
        groups: dict[tuple, list[Event]] = {}
        for e in d.events:
            if not e.message.status and e.message.method != "ACK":
                groups.setdefault((e.inbound, e.message.key), []).append(e)
        for (inbound, _), sends in groups.items():
            arrived = any(e.sbc if inbound else e.outside for e in sends)
            covers = self.scene.sbc_covers if inbound else self.scene.outside_covers
            if arrived or not any(covers(e.t) for e in sends):
                continue
            m = sends[0].message
            into = f", {minutes(sends[0].t - self.answer.t)} into the call" if self.answer else ""
            names = {"INVITE": "call refresh", "UPDATE": "call refresh", "BYE": "hang-up"}
            what = names.get(m.method, m.method)
            if not inbound:
                return Finding("request_blocked", "firewall", "proven", f"Our firewall stopped our {what}",
                               [f"Our SBC sent {m.method} {times(len(sends))}{into}. It never came out on the other side."],
                               f"Let the SBC reach {m.dst} on port {m.dport}.", mark=[_row(d, e) for e in sends])
            why = [(f"The carrier sent {'re-INVITE' if m.method == 'INVITE' else m.method} {times(len(sends))}{into}. Each one is in the outside capture, "
                   "none is in the SBC capture.")]
            began = d.events[0].message
            if d.events[0].inbound and began.src != m.src:
                why.append(f"The call was set up from {began.src}. This message came from {m.src}, "
                           "another address of the carrier.")
            why += self.quote(m.src, 5060)
            gone = next((e for e in d.find("BYE", inbound=True) if not e.sbc), None)
            if gone:
                why.append(f"The carrier then ended the call at {minutes(gone.t - self.answer.t) if self.answer else '?'}. "
                           "That BYE was refused as well, so our side kept the line open.")
            return Finding("request_blocked", "firewall", "proven",
                           f"Our firewall refused the carrier's {what}, {times(len(sends))}", why,
                           f"Add {m.src} to the addresses that may reach the SBC on the SIP port.",
                           mark=[_row(d, e) for e in sends], proposal={"fw_sip_sources": m.src})
        return None

    def no_refresh(self) -> Finding | None:
        timer = self.answer.message.session_timer if self.answer else None
        if not timer or self.end - self.answer.t < timer[0] / 2 - 1 or (self.byes and self.byes[0][1] != "us"):
            return None
        d, (seconds, refresher) = self.leg, timer
        later = [e for m in ("INVITE", "UPDATE") for e in d.find(m) if e.t > self.answer.t + 1]
        if later:
            return None
        theirs = d.invite.inbound == (refresher != "uas")
        half = minutes(seconds / 2)
        why = [(f"The two sides agreed to refresh the call every {half}, and that the {'carrier' if theirs else 'SBC'} does it. "
               f"No refresh is in the capture. The call ended after {self.lasted()}.")]
        mark = [_row(d, self.answer)]
        if not theirs:
            return Finding("refresh_not_sent", "sbc", "likely", "Our SBC did not refresh the call", why,
                           "Turn on session refresh on this trunk of the SBC.", mark=mark, header="Session-Expires")
        due = self.answer.t + seconds / 2
        if d.at_outside and self.scene.outside_covers(due):
            return Finding("refresh_never_sent", "carrier", "proven", "The carrier did not refresh the call",
                           [*why, "It did not come to the outside of our firewall either."],
                           "Send the carrier the Call-ID and the time the refresh was due.", mark=mark,
                           header="Session-Expires")
        near = [r for r in self.refusals if r.dport == 5060 and abs(r.t - due) < 60]
        if near:
            return Finding("refresh_missing", "firewall", "likely", "Our firewall probably refused the carrier's call refresh",
                           [*why, *self.quote(near[0].src, 5060),
                            "The log has no Call-ID, so it does not prove that this was the same call."],
                           f"Add {near[0].src} to the addresses that may reach the SBC, once it is proven.",
                           [NEED_OUTSIDE], mark, "Session-Expires", {"fw_sip_sources": near[0].src})
        return Finding("refresh_missing", "unknown", "open", "The call refresh is missing: carrier or firewall",
                       [*why, "From the SBC alone nobody can tell if the carrier did not send it or the firewall dropped it."],
                       "Change nothing yet.", [NEED_OUTSIDE, *([] if self.has_firewall else ["The firewall log of that time."])],
                       mark, "Session-Expires")

    def silent_side(self) -> Finding | None:
        if not self.answer or self.end - self.answer.t < 3:
            return None
        outside, inside = self.heard("in", "outside"), self.heard("in", "sbc")
        ours = self.our_media.message.media if self.our_media else None
        port = ours[1] if ours else 0
        refused = self.refused(port) if port else []
        if not self.has_audio and sum(r.count for r in refused) < 50:
            return None  # a stray refusal does not prove a silent call when the audio itself was not captured
        private = bool(ours and is_private(ours[0]) and not is_private(self.leg.far))
        mark = ["audio-in"]
        move = f"Bring the SBC audio ports and the ports the firewall lets in into line. This call used port {port}."
        if outside and inside == 0 or (not inside and refused):
            why = ["The agent hears nothing, the caller hears the agent."]
            if outside:
                why.append(f"{outside:,} audio packets from the carrier came to the outside of our firewall on port {port}. "
                           f"{'None reached the SBC.' if inside == 0 else ''}".strip())
            if inside is None or not outside:
                why = ["The caller's audio was refused, so the agent hears nothing."]
            return Finding("audio_blocked", "firewall", "proven", "Our firewall refused the caller's audio",
                           [*why, *self.quote(refused[0].src if refused else "", port)], move, mark=mark,
                           proposal={"audio_port": port})
        if inside == 0 and (self.heard("out", "sbc") or 0) > 50:
            if private and not outside:
                return Finding("audio_private_address", "sbc", "likely" if outside is None else "proven",
                               "Our SBC asked for audio at an address the carrier cannot reach",
                               [f"Our answer says: send audio to {ours[0]}. That is a private address.",
                                "No audio packet from the carrier is in the files."],
                               "Put the public address in the media line (SDP) on this trunk of the SBC.",
                               [self.need_audio("outside")] if outside is None else [], [_row(self.leg, self.our_media)], "c=")
            if outside == 0:
                return Finding("audio_never_sent", "carrier", "proven", "The carrier sent no audio",
                               [f"We asked for audio at {ours[0]} port {port}." if ours else "",
                                "Not one audio packet came to the outside of our firewall."],
                               "Send the carrier the Call-ID and the address and port we gave.", mark=mark)
            return Finding("audio_missing", "unknown", "open", "The caller's audio is missing: carrier or firewall",
                           [f"The SBC sent {self.heard('out', 'sbc'):,} audio packets and received none on port {port}.",
                            *(["The outside capture holds no audio, so it cannot show where the other half went."] if self.deaf else
                              ["From the SBC alone nobody can tell where the other half went."])], "Change nothing yet.",
                           [self.need_audio("outside"), *([] if self.has_firewall else ["The firewall log of that time."])], mark)
        sent, left = self.heard("out", "sbc"), self.heard("out", "outside")
        if sent and left == 0:
            return Finding("audio_blocked_out", "firewall", "proven", "Our firewall stopped our audio on the way out",
                           [f"The SBC sent {sent:,} audio packets. None is in the outside capture."],
                           "Let the SBC send audio to the carrier's media address.", mark=["audio-out"])
        if sent == 0 and (inside or 0) > 50:
            return Finding("audio_not_sent_by_us", "sbc", "likely", "Our SBC sent the caller no audio",
                           [f"The SBC received {inside:,} audio packets and sent none."],
                           "Look at the leg behind the SBC: it may be silent there too.",
                           ["A capture of the audio between the SBC and Amazon Connect."], ["audio-out"])
        return None

    def cut_by_carrier(self) -> Finding | None:
        if not self.byes or self.byes[0][1] != "carrier":
            return None
        event = self.byes[0][0]
        reason = event.message.reason
        if not reason or not _abnormal(reason):
            return None
        protocol, code, text = reason
        words = Q850.get(code, "") if protocol == "Q.850" else SIP.get(code, "")
        why = [f"The first hang-up, {self.lasted()} into the call, came from the carrier. Its BYE gives the reason "
               f"{protocol} {code}" + (f", {words}" if words else "") + "."]
        if self.has_audio and self.heard("in", "sbc") and self.heard("out", "sbc"):
            why.append("Audio was flowing both ways until then.")
        return Finding("carrier_cut", "carrier", "proven", f"The carrier cut the call: {text or words or code}", why,
                       "No setting of ours repairs this. Send the carrier the ticket below.", mark=[_row(self.leg, event)],
                       header="Reason")

    def ended_behind_sbc(self) -> Finding | None:
        if not self.answer or not self.byes or self.byes[0][1] == "carrier":
            return None
        event, who = self.byes[0]
        reason = str(self.record.get("DisconnectReason", "")) if self.record else ""
        mark = [_row(self.behind if who == "connect" else self.leg, event)]
        first = (f"The Amazon Connect side hung up first, {self.lasted()} into the call. Our SBC only passed it on."
                 if who == "connect" else f"Our SBC ended the call, {self.lasted()} in.")
        if reason == "CONTACT_FLOW_DISCONNECT":
            failed = flow_error(self.flow, self.record["ContactId"])
            why = [first, "The contact record says CONTACT_FLOW_DISCONNECT: a block in the flow hung up, not a person."]
            if not failed:
                return Finding("flow_drop", "flow", "likely", "Our contact flow hung up on the caller", why,
                               "Find the block that leads to Disconnect.", [NEED_FLOW], mark)
            parameters = failed.get("Parameters")
            parameters = parameters if isinstance(parameters, dict) else {}
            name = str(parameters.get("FunctionArn", "")).rsplit(":", 1)[-1]
            limit = str(parameters.get("TimeLimit", ""))
            why.append(f"Just before it, the flow log says of the lookup {name or 'block'}: \"{failed.get('Results')}\""
                       + (f" Its time limit is {int(limit) / 1000:g} s." if limit.isdigit() else ""))
            why.append("The error branch of that block leads to Disconnect.")
            return Finding("flow_drop", "flow", "proven", "Our contact flow hung up when a lookup failed", why,
                           "Lead the error branch of that block to the queue, so the caller still reaches a person.",
                           mark=mark, proposal={"flow_on_error": "queue"})
        if reason == "TELECOM_PROBLEM":
            return Finding("connect_telecom", "connect", "proven", "Amazon Connect reports a telecom fault",
                           [first, "The contact record says TELECOM_PROBLEM."],
                           "Open an AWS Support case with the ContactId and the times below.", mark=mark)
        if reason == "AGENT_DISCONNECT":
            return Finding("agent_hung_up", "none", "clean", "No fault: the agent hung up",
                           [first, "The contact record says AGENT_DISCONNECT."], "Nothing to repair.", mark=mark)
        if who == "connect":
            told = f"The contact record says {reason}, which does not fit." if reason else ""
            return Finding("connect_side_ended", "unknown", "open", "The Amazon Connect side hung up, and the files do not say why",
                           [first, *([told] if told else [])], "Do not open a carrier ticket: the carrier did not end this call.",
                           [] if self.record else [NEED_RECORD, NEED_FLOW], mark)
        given = event.message.reason
        return Finding("sbc_ended", "sbc" if self.behind else "unknown", "likely" if self.behind else "open",
                       "Our SBC ended the call",
                       [first, *([f'Its BYE says "{given[2] or given[1]}".'] if given else [])],
                       "Look in the SBC log at that second.", [] if self.behind else [NEED_RECORD, NEED_SBC], mark)

    def choppy(self) -> Finding | None:
        for way in ("in", "out"):
            first, second = ("outside", "sbc") if way == "in" else ("sbc", "outside")
            before, after = self.loss(way, first), self.loss(way, second)
            worst = max(before or 0, after or 0)
            if worst < LOSS_LIMIT:
                continue
            mark = [f"audio-{way}"]
            if before is not None and after is not None and after - before >= LOSS_LIMIT and after - before >= before:
                flood = [r for r in self.refusals if "flood" in r.reason.lower()]
                return Finding(
                    "loss_at_firewall", "firewall", "proven", "Our firewall is dropping part of the audio",
                    [(f"On its way {'in' if way == 'in' else 'out'}, {before:g}% of the audio was missing before our firewall "
                     f"and {after:g}% behind it."),
                     *([f'The firewall log says: "{flood[0].line.split(" ", 2)[-1]}"'] if flood else [])],
                    "Raise the UDP flood limit for the carrier's media address." if flood
                    else "Look at the firewall's rate limits and its load at that time.",
                    mark=mark, proposal={"udp_flood_pps": True} if flood else {})
            if before is None and way == "out":
                return Finding("loss_unplaced", "unknown", "open", "Audio is missing: our firewall or our SBC",
                               [f"{after:g}% of our audio was missing outside the firewall.",
                                "Without the audio at the SBC nobody can tell where it was lost."],
                               "Change nothing yet.", [self.need_audio("sbc")], mark)
            if before is None:
                flood = [r for r in self.refusals if "flood" in r.reason.lower()]
                return Finding("loss_unplaced", "firewall" if flood else "unknown", "likely" if flood else "open",
                               "Our firewall is probably dropping part of the audio" if flood
                               else "Audio is missing: carrier or firewall",
                               [f"{after:g}% of the caller's audio did not reach the SBC.",
                                *([f'The firewall log says: "{flood[0].line.split(" ", 2)[-1]}"'] if flood else
                                  ["From the SBC alone nobody can tell where it was lost."])],
                               "Change nothing yet.", [self.need_audio("outside")], mark)
            if way == "in":
                return Finding("loss_before_edge", "carrier", "proven", "The audio was already broken when it came to us",
                               [f"{before:g}% of the caller's audio was missing at the outside of our firewall."],
                               "Send the carrier the Call-ID, the loss and the times.", mark=mark)
            return Finding("loss_from_sbc", "sbc", "likely", "The audio was already broken when it left our SBC",
                           [f"{before:g}% of our audio was missing at the SBC."],
                           "Look at the leg behind the SBC.", ["A capture of the audio between the SBC and Amazon Connect."], mark)
        return None

    def normal_end(self) -> Finding:
        missing = []
        if not self.has_audio:
            missing.append("No audio packets are in the files, so sound was not checked.")
        who = f"The caller hung up after {self.lasted()}, as people do." if self.byes else "The files do not hold the end of the call."
        if self.deaf and self.byes:
            place = "outside" if self.deaf == ["outside"] else "SBC"
            return Finding("sound_half_checked", "unknown", "open", "No fault found, but the sound was checked on one side only",
                           [who if self.caller_ended else f"The call ended after {self.lasted()}.",
                            f"The {place} capture holds no audio. It was probably filtered to SIP."],
                           "Change nothing yet.", [NEED_AUDIO[self.deaf[0]]])
        if self.leg.at_outside and not self.leg.at_sbc:
            return Finding("one_side_only", "unknown", "open", "Nothing wrong outside the firewall",
                           [who, *missing, "What happened behind the firewall is not in the files."], "Change nothing yet.",
                           [NEED_SBC])
        if not self.byes:
            return Finding("no_end", "unknown", "open", "The capture stops before the call ends", [who, *missing],
                           "Change nothing yet.", ["A longer capture that holds the end of the call."])
        if self.caller_ended:
            return Finding("caller_hung_up", "none", "clean", "No fault: the caller hung up", [who, *missing], "Nothing to repair.")
        return Finding("end_unclear", "unknown", "open", "The capture does not show why the call ended", missing, "Change nothing yet.",
                       [NEED_OUTSIDE, NEED_SBC])

    # What the screen shows -------------------------------------------------------------

    def lasted(self) -> str:
        return minutes(self.end - self.answer.t) if self.answer else "no time"

    def quote(self, src: str, port: int) -> list[str]:
        lines = self.refused(port, src)
        if not lines:
            return []
        total = sum(r.count for r in lines)
        return [f"The firewall log shows {total:,} refused packet{'s' if total != 1 else ''} from {lines[0].src} to port {port}."]

    def says(self) -> list[dict]:
        out = []
        theirs = next((e for e, who in self.byes if who == "carrier"), None)
        ours = next((e for e, who in self.byes if who == "us"), None)
        if theirs and theirs.message.reason and _abnormal(theirs.message.reason):
            protocol, code, text = theirs.message.reason
            out.append({"who": "Carrier", "says": f"We hung up: {text or Q850.get(code) or SIP.get(code) or 'no text'} ({protocol} {code})"})
        elif theirs:
            out.append({"who": "Carrier", "says": "The caller hung up"})
        elif ours:
            out.append({"who": "Carrier", "says": "Your SBC hung up"})
        if ours:
            given = ours.message.reason
            out.append({"who": "SBC", "says": f"I hung up: {given[2]}" if given and given[2] else "I passed on a hang-up"})
        if self.record:
            out.append({"who": "Amazon Connect", "says": str(self.record.get("DisconnectReason") or "no reason in the record")})
        return out

    def checks(self) -> list[dict]:
        rows = []

        def add(ask: str, state: str, answer: str) -> None:
            rows.append({"ask": ask, "state": state, "answer": answer})

        d = self.leg
        if self.answer:
            acks = d.find("ACK", cseq=self.answer.message.cseq)
            got = [e for e in acks if (e.sbc if d.at_sbc else True)] if not self.answer.inbound else acks
            add("Did our answer get its ACK?", "ok" if got else "bad",
                "Yes" if got else "No, it was seen outside only" if acks else "No, it is in no file")
        elif d.invite:
            add("Was the call answered?", "bad", d.final.message.label if d.final else "No")
        came = [e for e in d.events if e.inbound]
        if self.both:
            through = sum(e.sbc for e in came)
            add("Did every carrier message get through the firewall?", "ok" if through == len(came) else "bad",
                f"{through} of {len(came)}")
        else:
            add("Did every carrier message get through the firewall?", "unknown", "Needs captures from both sides of it")
        for way, ask in (("in", "Did the caller's audio reach us?"), ("out", "Did our audio leave?")):
            points = [(p, self.heard(way, p)) for p in (("outside", "sbc") if way == "in" else ("sbc", "outside"))]
            points = [(p, n) for p, n in points if n is not None]
            if not self.has_audio or not points:
                add(ask, "unknown", "No audio in the files")
                continue
            names = {"outside": "outside the firewall", "sbc": "at the SBC"}
            text = ", ".join(f"{n:,} packets {names[p]}" + (f" ({self.loss(way, p):g}% lost)" if n else "") for p, n in points)
            broken = any(n == 0 or (self.loss(way, p) or 0) >= LOSS_LIMIT for p, n in points)
            end = "sbc" if way == "in" else "outside"
            arrived = end in dict(points)
            add(ask, "bad" if broken else "ok" if arrived else "unknown", text + ("" if arrived else f", not recorded {names[end]}"))
        if self.byes:
            event, who = self.byes[0]
            name = {"carrier": "The carrier side", "us": "Our SBC", "connect": "The Amazon Connect side"}[who]
            reason = event.message.reason
            words = reason and (Q850.get(reason[1], "") if reason[0] == "Q.850" else reason[2])
            if self.caller_ended:
                name += " (normal hang-up)"
            elif who == "carrier":
                name += f" ({reason[0]} {reason[1]}{', ' + words if words else ''})"
            agent = self.record and self.record.get("DisconnectReason") == "AGENT_DISCONNECT"
            add("Who hung up first?", "ok" if self.caller_ended or agent else "bad",
                name + (f", {self.lasted()} into the call" if self.answer else ""))
        else:
            add("Who hung up first?", "unknown", "No hang-up in the files")
        if self.record:
            reason = str(self.record.get("DisconnectReason") or "no reason given")
            wrong = reason == "CUSTOMER_DISCONNECT" and not self.caller_ended
            add("What does Amazon Connect say?", "ok" if reason in ("CUSTOMER_DISCONNECT", "AGENT_DISCONNECT") and not wrong
                else "bad", reason + (", but the caller did not hang up first" if wrong else ""))
        else:
            add("What does Amazon Connect say?", "unknown", "No contact record for this call in the files")
        return rows

    def ladder(self) -> list[dict]:
        rows = []
        for d, lanes in ((self.leg, "carrier"), (self.behind, "connect")):
            for e in d.events if d else []:
                rows.append({"id": _row(d, e), "t": round(e.t - self.start, 3), "at": stamp(e.t), "leg": lanes, "in": e.inbound,
                             "outside": e.outside, "sbc": e.sbc, "label": "re-INVITE" if e.message.label == "INVITE" and ";tag=" in e.message.get("to") else e.message.label,
                             "answer": bool(e.message.status),
                             "src": f"{e.message.src}:{e.message.sport}", "dst": f"{e.message.dst}:{e.message.dport}",
                             "raw": e.message.raw[:6000]})
        if self.has_audio:
            for way in ("in", "out"):
                rows.append({"id": f"audio-{way}", "t": round(self.answer.t - self.start + 0.1, 3), "at": stamp(self.answer.t),
                             "leg": "audio", "in": way == "in", "outside": bool(self.heard(way, "outside")),
                             "sbc": bool(self.heard(way, "sbc")), "label": "Audio from the caller" if way == "in" else "Audio to the caller",
                             "answer": False, "src": "", "dst": "", "raw": ""})
        return sorted(rows, key=lambda r: r["t"])


def _abnormal(reason: tuple[str, int, str]) -> bool:
    protocol, code, _ = reason
    return code not in Q850_NORMAL if protocol == "Q.850" else code >= 400


def _digits(number: str) -> str:
    return "".join(c for c in number if c.isdigit())[-10:]


def _row(d: Dialog, e: Event) -> str:
    return f"{d.call_id}/{d.events.index(e)}"


def stamp(t: float) -> str:
    return datetime.fromtimestamp(t, UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


__all__ = ["Evidence", "View", "diagnose"]
