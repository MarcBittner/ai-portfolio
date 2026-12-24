from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import convert, rehearse, sample

WEB = Path(__file__).parent / "web"
app = FastAPI(title="Classic release to YAML cutover")


class Approval(BaseModel):
    approvers: list[str] = Field(max_length=10)
    allowSelfApproval: bool = True
    timeoutMinutes: int = convert.DEFAULT_APPROVAL_TIMEOUT


class Environment(BaseModel):
    approval: Approval | None = None
    alertGate: bool = False
    exclusiveLock: bool = False


class Candidate(BaseModel):
    yaml: str = Field(max_length=20_000)
    environments: dict[str, Environment] = Field(default_factory=dict, max_length=10)


class Conversion(BaseModel):
    controls: bool


@app.exception_handler(rehearse.Unreadable)
def unreadable(_: Request, error: rehearse.Unreadable):
    return JSONResponse({"detail": str(error)}, status_code=422)


@app.exception_handler(RequestValidationError)
def invalid(_: Request, error: RequestValidationError):
    return JSONResponse({"detail": "The request is too large or not in the expected shape."}, status_code=422)


def _rehearse(candidate):
    checks = {name: env.model_dump() for name, env in candidate.environments.items()}
    rows = rehearse.rehearse(sample.RELEASE, candidate.yaml, checks)
    used = [s["environment"] for s in rehearse.read_yaml(candidate.yaml, checks)["stages"] if s["environment"]]
    return rows, [{"name": n, "configured": n in checks} for n in used]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/sample")
def start():
    stages = [
        {
            "name": env["name"],
            "tasks": [t["name"] for t in env["workflowTasks"]],
            "approval": convert.approval_of(env),
            "gates": [g["name"] for g in env["preDeploymentGates"]["gates"]],
            "mainOnly": any(c["conditionType"] == "artifact" for c in env["conditions"]),
            "queue": next(s["queue"] for s in rehearse.read_classic(sample.RELEASE)["stages"] if s["name"] == env["name"]),
            "groups": env["variableGroups"],
        }
        for env in sample.RELEASE["environments"]
    ]
    return {"name": sample.RELEASE["name"], "stages": stages, "rows": rehearse.rehearse(sample.RELEASE, None, {})}


@app.post("/api/convert")
def converted(body: Conversion):
    return {"yaml": convert.to_yaml(sample.RELEASE, body.controls)}


@app.get("/api/checks")
def checks():
    return convert.environment_checks(sample.RELEASE)


@app.post("/api/rehearse")
def rehearsal(body: Candidate):
    rows, environments = _rehearse(body)
    return {"rows": rows, "environments": environments}


@app.post("/api/cutover")
def cutover(body: Candidate):
    if not body.yaml.strip():
        return JSONResponse({"detail": "Cut over refused: there is no YAML pipeline yet.", "differences": []}, 409)
    rows, environments = _rehearse(body)
    differences = [r["title"] for r in rows if not r["same"]]
    if differences:
        detail = f"Cut over refused: {len(differences)} of {len(rows)} situations behave differently."
        return JSONResponse({"detail": detail, "differences": differences}, 409)
    names = ", ".join(e["name"] for e in environments)
    return {
        "detail": f"Cleared to cut over: all {len(rows)} situations behave the same.",
        "record": [
            "Merge azure-pipelines.yml to main.",
            f"Before the first run, confirm the checks on {names} and authorize the variable groups.",
            "Turn off the continuous deployment trigger on the classic release, so one merge cannot deploy twice.",
            "Keep the classic definition, disabled, until the first production run of the YAML has passed.",
        ],
    }


@app.get("/")
def page():
    return FileResponse(WEB / "index.html")


app.mount("/static", StaticFiles(directory=WEB), name="static")
