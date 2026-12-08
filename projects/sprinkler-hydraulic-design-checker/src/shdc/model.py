"""Data model and illustrative tables. Demo values, not a code reference."""

from pydantic import BaseModel, Field

SIZES = ["1", "1.25", "1.5", "2", "2.5", "3", "4"]
ID_IN = {"1": 1.049, "1.25": 1.380, "1.5": 1.610, "2": 2.067, "2.5": 2.469, "3": 3.068, "4": 4.026}
ELBOW_FT = {"1": 2, "1.25": 3, "1.5": 4, "2": 5, "2.5": 6, "3": 7, "4": 10}
TEE_FT = {"1": 5, "1.25": 6, "1.5": 8, "2": 10, "2.5": 12, "3": 15, "4": 20}
C_FACTOR = 120
PSI_PER_FT = 0.433

HAZARDS = {
    "light": {"label": "Light hazard", "density": 0.10, "area": 1500, "hose": 100, "max_cover": 225},
    "ordinary1": {"label": "Ordinary hazard group 1", "density": 0.15, "area": 1500, "hose": 250, "max_cover": 130},
    "ordinary2": {"label": "Ordinary hazard group 2", "density": 0.20, "area": 1500, "hose": 250, "max_cover": 130},
}


class Node(BaseModel):
    id: str
    x: float
    y: float
    z: float = 0
    k: float | None = None


class Pipe(BaseModel):
    id: str
    a: str
    b: str
    size: str = "2"
    fit: list[str] = Field(default_factory=list)


class Network(BaseModel):
    source: str = "S"
    nodes: list[Node]
    pipes: list[Pipe]


class Design(BaseModel):
    hazard: str = "light"
    coverage: float = Field(default=130, gt=0, le=400)
    static: float = Field(default=60, ge=0, le=250)
    residual: float = Field(default=50, ge=0, le=250)
    test_flow: float = Field(default=800, gt=0, le=5000)
