"""Build a branch-line sprinkler layout from a handful of parameters."""

from pydantic import BaseModel, Field

from .model import HAZARDS, SIZES, Design, Network, Node, Pipe

CEILING_FT = 10.0
RISER_RUN_FT = 10.0


class Params(BaseModel):
    hazard: str = "light"
    branches: int = Field(default=4, ge=1, le=12)
    heads_per_branch: int = Field(default=4, ge=1, le=10)
    head_spacing: float = Field(default=12, ge=4, le=20)
    line_spacing: float = Field(default=12, ge=4, le=20)
    branch_size: str = "1.5"
    main_size: str = "2.5"
    static: float = Field(default=60, ge=0, le=250)
    residual: float = Field(default=50, ge=0, le=250)
    test_flow: float = Field(default=800, gt=0, le=5000)


def validate(p: Params) -> None:
    if p.hazard not in HAZARDS:
        raise ValueError("unknown hazard")
    if p.branch_size not in SIZES or p.main_size not in SIZES:
        raise ValueError("pipe size must be one of " + ", ".join(SIZES))
    if p.residual > p.static:
        raise ValueError("residual pressure cannot exceed static pressure")


def build(p: Params) -> tuple[Network, Design]:
    validate(p)
    nodes = [Node(id="S", x=0, y=0, z=0)]
    pipes = [Pipe(id="R1", a="S", b="M1", size=p.main_size, fit=["elbow"])]
    prev = "M1"
    for i in range(1, p.branches + 1):
        y = RISER_RUN_FT + (i - 1) * p.line_spacing
        nodes.append(Node(id=f"M{i}", x=0, y=y, z=CEILING_FT))
        if i > 1:
            pipes.append(Pipe(id=f"M{i - 1}-{i}", a=prev, b=f"M{i}", size=p.main_size, fit=["tee"]))
        prev = f"M{i}"
        before = f"M{i}"
        for j in range(1, p.heads_per_branch + 1):
            hid = f"H{i}.{j}"
            nodes.append(Node(id=hid, x=j * p.head_spacing, y=y, z=CEILING_FT, k=5.6))
            pipes.append(Pipe(id=f"B{i}.{j}", a=before, b=hid, size=p.branch_size))
            before = hid
    design = Design(hazard=p.hazard, coverage=p.head_spacing * p.line_spacing, static=p.static, residual=p.residual, test_flow=p.test_flow)
    return Network(source="S", nodes=nodes, pipes=pipes), design
