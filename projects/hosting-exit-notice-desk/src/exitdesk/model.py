"""The plan a reader edits: contract terms, people, other work, clients still to move, moves already done."""
from datetime import date, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

HORIZON_WEEKS = 156
Skill = Literal["devops", "cloud", "systems"]
Site = Literal["us", "india"]
SKILLS: tuple[Skill, ...] = ("devops", "cloud", "systems")
SITES: tuple[Site, ...] = ("us", "india")
SKILL_LABEL = {"devops": "DevOps", "cloud": "Cloud", "systems": "Systems"}
SITE_LABEL = {"us": "US", "india": "India"}

Name = Annotated[str, Field(min_length=1, max_length=60)]
Money = Annotated[float, Field(ge=0, le=1e10)]
People = Annotated[int, Field(ge=0, le=200)]
Percent = Annotated[float, Field(ge=0, le=1000)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


class Hosting(Model):
    notice_due: date
    term_end: date
    monthly_fee: Money
    renewal_months: Annotated[int, Field(ge=1, le=36)]
    renewal_uplift_pct: Percent
    extension_months: Annotated[int, Field(ge=1, le=24)]
    extension_premium_pct: Percent
    holdover_pct: Percent
    holdover_max_months: Annotated[int, Field(ge=0, le=24)]

    @model_validator(mode="after")
    def dates_in_order(self):
        if self.notice_due > self.term_end:
            raise ValueError("the notice date must be on or before the end of the term")
        return self


class AwsYear(Model):
    end: date
    commitment: Money


class Aws(Model):
    baseline_monthly: Money
    spent_to_date: Money
    build_share_pct: Annotated[float, Field(ge=0, le=100)]
    years: Annotated[list[AwsYear], Field(min_length=1, max_length=4)]


class Pool(Model):
    us: People = 0
    india: People = 0
    run_us: People = 0
    run_india: People = 0


class Team(Model):
    devops: Pool = Pool()
    cloud: Pool = Pool()
    systems: Pool = Pool()


class Contractors(Model):
    lead_weeks: Annotated[int, Field(ge=0, le=52)]
    us_weekly: Money
    india_weekly: Money


class Need(Model):
    devops: People = 0
    cloud: People = 0
    systems: People = 0


class Work(Model):
    name: Name
    end: date
    us: Need = Need()
    india: Need = Need()
    cost_per_week: Money = 0
    can_pause: bool = True
    paused: bool = False
    why: Annotated[str, Field(max_length=200)] = ""


class Freeze(Model):
    start: date
    end: date

    @model_validator(mode="after")
    def dates_in_order(self):
        if self.end < self.start:
            raise ValueError("a freeze must end on or after the day it starts")
        return self


class Environment(Model):
    name: Name
    weeks: Annotated[float, Field(gt=0, le=104)]
    started: bool = False
    devops: People = 0
    cloud: People = 0
    systems: People = 0
    us_only: bool = False
    after: Annotated[str, Field(max_length=60)] = ""
    bake_weeks: Annotated[int, Field(ge=0, le=26)] = 2
    aws_monthly: Money = 0
    freezes: Annotated[list[Freeze], Field(max_length=12)] = []
    freeze_lifted: bool = False
    freeze_credit: Money = 0


class Finished(Model):
    name: Name
    planned: Annotated[float, Field(gt=0, le=200)]
    actual: Annotated[float, Field(gt=0, le=200)]


class Extra(Model):
    skill: Skill
    site: Site


class Plan(Model):
    as_of: date
    hosting: Hosting
    aws: Aws
    team: Team
    contractors: Contractors
    work: Annotated[list[Work], Field(max_length=10)] = []
    environments: Annotated[list[Environment], Field(min_length=1, max_length=20)]
    finished: Annotated[list[Finished], Field(min_length=3, max_length=100)]
    extra: Annotated[list[Extra], Field(max_length=12)] = []
    dark_tolerance_pct: Annotated[float, Field(ge=0, le=100)] = 5
    cutovers_per_weekend: Annotated[int, Field(ge=1, le=20)] = 1

    @property
    def monday(self) -> date:
        return self.as_of - timedelta(days=self.as_of.weekday())

    @model_validator(mode="after")
    def hangs_together(self):
        if self.as_of.year < 2000 or self.as_of.year > 2100:
            raise ValueError("the plan date must be between 2000 and 2100")
        last = self.monday + timedelta(weeks=HORIZON_WEEKS)
        ends = [("the hosting term", self.hosting.term_end), *(("an AWS commitment year", y.end) for y in self.aws.years)]
        for label, day in ends:
            if day < self.as_of or day > last:
                raise ValueError(f"{label} must end within three years after the plan date, not on {day}")
        years = [y.end for y in self.aws.years]
        if years != sorted(set(years)):
            raise ValueError("the AWS commitment years must be in date order")
        for label, names in (("client", [e.name for e in self.environments]), ("piece of work", [w.name for w in self.work])):
            twice = {n for n in names if names.count(n) > 1}
            if twice:
                raise ValueError(f"the {label} '{min(twice)}' is listed twice")
        before = {e.name: e.after for e in self.environments}
        for name, after in before.items():
            if after and after not in before:
                raise ValueError(f"'{name}' must follow '{after}', which is not in the list of clients to move")
            path = [name]
            while before[path[-1]]:
                path.append(before[path[-1]])
                if path[-1] in path[:-1]:
                    raise ValueError(f"these clients wait for each other: {' > '.join(path)}")
        return self
