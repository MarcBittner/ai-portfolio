"""One request in, one full answer out. Nothing is kept between requests."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field, field_validator

from . import gitpatch, plans, policy
from .bundle import MAX_TEXT, read_bundle
from .commands import parse, parse_fix
from .errors import InputError
from .merge import clean, show_path
from .sim import HORIZON, Settings, Sim, gate_for


class SettingsIn(BaseModel):
    start: datetime = datetime(2026, 11, 12, 3, 12, tzinfo=UTC)
    reviewMinutes: int = Field(12, ge=0, le=720)
    gainMinutes: int = Field(10, ge=0, le=720)
    nextMergeMinutes: int = Field(358, ge=0, le=1440)
    nextReleaseMinutes: int = Field(560, ge=0, le=1440)
    selfHealSeconds: int = Field(5, ge=1, le=600)
    gitPollSeconds: int = Field(180, ge=1, le=3600)
    allowHold: bool = True

    @field_validator("start")
    @classmethod
    def _utc(cls, v):
        if not 2000 <= v.year <= 2100:
            raise ValueError("the clock must be between 2000 and 2100")
        return v.replace(tzinfo=UTC) if v.tzinfo is None else v.astimezone(UTC)

    def read(self):
        return Settings(self.start, self.reviewMinutes, self.gainMinutes, self.nextMergeMinutes, self.nextReleaseMinutes,
                        self.selfHealSeconds, self.gitPollSeconds, self.allowHold)


class Request(BaseModel):
    fix: str = Field(max_length=20_000)
    argo: str = Field(max_length=MAX_TEXT)
    git: str = Field(max_length=MAX_TEXT)
    live: str = Field("", max_length=MAX_TEXT)
    previous: str = Field("", max_length=MAX_TEXT)
    policy: str = Field("", max_length=MAX_TEXT)
    settings: SettingsIn = SettingsIn()


class Case:
    """Everything worked out once from a request, before any runbook is played."""

    def __init__(self, req):
        self.cfg = req.settings.read()
        self.bundle = read_bundle(req.argo, req.git, req.live, req.previous)
        self.steps = parse_fix(req.fix)
        self.fields, self.before, self.after = plans.fix_effect(self.bundle, self.steps)
        if not self.fields and not any(s.only_acts for s in self.steps):
            raise InputError("These commands change nothing: the live objects already look like that")
        self.violations = policy.check(self.bundle.live, self.after, policy.read_policy(req.policy))
        self.rewrite = plans.rewrite(self.bundle, self.steps, self.fields)
        self.gate = gate_for(self.bundle.app, self.bundle.projects, self.cfg.start)
        self.hotfix, self.diff, self.layout_kept, self.problem = None, "", True, None
        self._write_hotfix()

    def _write_hotfix(self):
        if not self.fields:
            return
        scaled = next((k for k, p in self.fields if p == ("spec", "replicas") and
                       plans.autoscaler_of(self.bundle.live, k)), None)
        if scaled:
            self.problem = f"the autoscaler sets the replicas of {scaled[2]}, not Git"
            return
        try:
            objs, self.diff, self.layout_kept = gitpatch.hotfix(self.bundle.git_text, self.bundle.git_raw, self.steps,
                                                                self.bundle.previous)
            if not objs:
                self.diff = ""
                raise InputError("it would leave the app empty in Git, and automated sync skips an empty app")
            self.hotfix = {k: clean(o) for k, o in objs.items()}
        except InputError as e:
            self.problem = str(e)

    def play(self, plan_id, lines, steps):
        return plans.judge(plan_id, lines, Sim(self.bundle, self.cfg, self.fields, self.hotfix), steps)

    def with_record(self, plan, reason=""):
        plan["record"] = plans.record(self.bundle, self.cfg, plan, self.fields, self.before, self.diff, reason,
                                      self.violations)
        return plan


def assess(req):
    case = Case(req)
    books = plans.runbooks(case.bundle, case.cfg, case.steps, case.hotfix, case.gate)
    played = [case.play(k, lines, parse("\n".join(lines))) for k, lines in books.items()]
    chosen, reason = plans.recommend(case.bundle, case.cfg, played, case.violations, case.rewrite, case.problem)
    for p in played:
        case.with_record(p, reason if p["id"] == chosen else "")
    return {
        "app": case.bundle.app["metadata"]["name"],
        "parent": case.bundle.parent["metadata"]["name"] if case.bundle.parent else None,
        "start": case.cfg.start.isoformat(), "horizon": HORIZON,
        "fields": [{"object": f"{k[1]} {k[2]}", "path": show_path(p) or "object", "from": case.before.get((k, p)),
                    "to": v} for (k, p), v in case.fields.items()],
        "plans": played, "recommended": chosen, "reason": reason, "rewrite": case.rewrite,
        "findings": plans.findings(case.bundle, case.fields, case.after, case.gate),
        "violations": case.violations, "diff": case.diff, "layoutKept": case.layout_kept,
        "hotfixProblem": case.problem,
    }


def run_own(req, runbook):
    case = Case(req)
    steps = parse(runbook)
    if not steps:
        raise InputError("the runbook is empty")
    return case.with_record(case.play("own", runbook.strip().splitlines(), steps))
