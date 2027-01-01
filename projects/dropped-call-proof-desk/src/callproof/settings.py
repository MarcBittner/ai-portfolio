"""The settings that can be changed on the screen, and what they cost at the busiest hour."""

import ipaddress
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CARRIER_RANGE = "198.51.100.16/28"  # what the invented carrier publishes for its signalling addresses
PORTS_A_CALL = 4  # audio and its control channel, on both legs of the SBC
PPS = 50


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    sbc_contact: Literal["private", "public"] = "private"
    fw_sip_sources: str = Field("198.51.100.20", max_length=400)
    sbc_rtp_low: int = Field(10000, ge=1024, le=65535)
    sbc_rtp_high: int = Field(20000, ge=1024, le=65535)
    fw_rtp_low: int = Field(16384, ge=1024, le=65535)
    fw_rtp_high: int = Field(32767, ge=1024, le=65535)
    udp_flood_pps: int = Field(2800, ge=1, le=1_000_000)
    flow_on_error: Literal["disconnect", "queue"] = "disconnect"
    peak_calls: int = Field(220, ge=1, le=10_000)

    @field_validator("fw_sip_sources")
    @classmethod
    def addresses(cls, text: str) -> str:
        parts = [p for p in text.replace(",", " ").split() if p]
        if not parts:
            raise ValueError("Name at least one carrier address, or no call can come in.")
        networks = []
        for part in parts:
            try:
                networks.append(ipaddress.IPv4Network(part, strict=False))
            except ValueError:
                raise ValueError(f"{part[:40]} is not an IPv4 address or range.") from None
        return ", ".join(str(n.network_address) if n.prefixlen == 32 else str(n) for n in networks)

    @model_validator(mode="after")
    def ranges(self) -> "Settings":
        if self.sbc_rtp_high - self.sbc_rtp_low < PORTS_A_CALL - 1:
            raise ValueError("The SBC audio range must run from a lower to a higher port and hold at least 4 ports.")
        if self.fw_rtp_high <= self.fw_rtp_low:
            raise ValueError("The firewall audio range must run from a lower to a higher port.")
        return self

    def networks(self) -> list[ipaddress.IPv4Network]:
        return [ipaddress.IPv4Network(part) for part in self.fw_sip_sources.split(", ")]

    def calls_by_ports(self) -> int:
        return (self.sbc_rtp_high - self.sbc_rtp_low + 1) // PORTS_A_CALL

    def audio_port(self, spot: float) -> int:
        return self.sbc_rtp_low + self.sbc_rtp_low % 2 + int(spot * self.calls_by_ports()) * PORTS_A_CALL


def risks(s: Settings) -> list[dict]:
    """What six calls cannot show: the whole port range, the busiest hour, and strangers on the SIP port."""
    size = s.sbc_rtp_high - s.sbc_rtp_low + 1
    shared = max(0, min(s.sbc_rtp_high, s.fw_rtp_high) - max(s.sbc_rtp_low, s.fw_rtp_low) + 1)
    share = 100 * (size - shared) / size
    need = s.peak_calls * PPS
    strangers = [str(n) for n in s.networks() if not n.subnet_of(ipaddress.IPv4Network(CARRIER_RANGE))]
    return [
        {"id": "overlap", "name": "Audio ports", "ok": size == shared,
         "text": f"The firewall lets in all {size:,} ports the SBC uses." if size == shared else
                 f"The firewall refuses {size - shared:,} of the {size:,} ports the SBC uses. "
                 f"About {share:.0f}% of calls will have no sound from the caller."},
        {"id": "ports", "name": "Room at peak", "ok": s.calls_by_ports() >= s.peak_calls,
         "text": f"{size:,} ports at {PORTS_A_CALL} a call carry {s.calls_by_ports():,} calls. You expect {s.peak_calls:,}."},
        {"id": "flood", "name": "Flood limit at peak", "ok": s.udp_flood_pps >= need,
         "text": f"{s.peak_calls:,} calls at {PPS} packets a second are {need:,}. The limit is {s.udp_flood_pps:,}"
                 + ("." if s.udp_flood_pps >= need else
                    f", so {100 * (1 - s.udp_flood_pps / need):.0f}% of the audio would be dropped at peak.")},
        {"id": "strangers", "name": "Who can reach SIP", "ok": not strangers,
         "text": f"Only addresses in the carrier's range {CARRIER_RANGE}." if not strangers else
                 f"{', '.join(strangers[:3])} reaches beyond the carrier's range {CARRIER_RANGE}. "
                 "Strangers could place calls at your cost."},
    ]
