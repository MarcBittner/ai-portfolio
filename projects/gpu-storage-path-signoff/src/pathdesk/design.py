"""The joint design as the reader writes it: what is promised, how the node is wired, who signs for what."""
import re
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .parse import BadInput

Positive = Annotated[float, Field(gt=0, le=100_000, allow_inf_nan=False)]
Share = Annotated[float, Field(gt=0, le=1, allow_inf_nan=False)]
NicName = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$")]
Port = Annotated[str, Field(pattern=r"^Ethernet\d{1,4}$")]
Label = Annotated[str, Field(min_length=1, max_length=60)]
Version = Annotated[str, Field(pattern=r"^\d[\w.-]{0,40}$")]
Owner = Literal["server", "network", "platform", "storage"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Storage(Strict):
    servers: Annotated[int, Field(gt=0, le=10_000)]
    read_gb_s_per_server: Positive
    transport: Literal["userspace-rdma", "nvme-of"]


class LabLimits(Strict):
    copy_through_host_memory_gb_s_per_socket: Positive
    through_root_complex_gb_s_per_socket: Positive
    between_sockets_gb_s: Positive


class Partner(Strict):
    name: Label
    lead_days: Annotated[float, Field(ge=0, le=365, allow_inf_nan=False)]


class Partners(Strict):
    server: Partner
    network: Partner
    platform: Partner
    storage: Partner


class Versions(Strict):
    driver: dict[Owner, tuple[Version, Version]] = {}
    kernel: dict[Owner, tuple[Version, Version]] = {}
    ofed: dict[Owner, tuple[Version, Version]] = {}


class Design(Strict):
    name: Label
    promise_gb_s_per_gpu: Positive
    storage: Storage
    nic_gbps: Positive
    round_trip_us: Positive
    pairs: Annotated[dict[Annotated[int, Field(ge=0, le=999)], NicName], Field(min_length=1, max_length=16)]
    leaf_ports: dict[NicName, Port] = {}
    lab_limits: LabLimits
    healthy_run_reaches: Share
    explained_from: Share
    partners: Partners
    supported_versions: Versions = Versions()


class PlainLoader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise yaml.YAMLError("aliases are not used in a design")
        return super().compose_node(parent, index)


def load(text, promise=None):
    try:
        raw = yaml.load(text, Loader=PlainLoader)
    except (yaml.YAMLError, RecursionError, ValueError) as e:
        mark = getattr(e, "problem_mark", None)
        raise BadInput(f"The design is not readable YAML{f', see line {mark.line + 1}' if mark else ''}.") from None
    if not isinstance(raw, dict):
        raise BadInput("The design is empty or not a list of \"name: value\" lines.")
    if promise is not None:
        raw["promise_gb_s_per_gpu"] = promise
    try:
        return Design(**raw)
    except (ValidationError, TypeError) as e:
        if isinstance(e, TypeError):
            raise BadInput("The design has a name that is not text.") from None
        first = e.errors()[0]
        where = " > ".join(str(x)[:40] for x in first["loc"])
        raise BadInput(f"The design needs a change at \"{where}\": {first['msg'][:160]}.") from None


def numbers(version):
    return tuple(int(x) for x in re.findall(r"\d{1,9}", version))


def inside(version, low, high):
    """570.86 is inside a range that ends at 570: the top covers its point releases."""
    v, top = numbers(version), numbers(high)
    return v >= numbers(low) and v[: len(top)] <= top
