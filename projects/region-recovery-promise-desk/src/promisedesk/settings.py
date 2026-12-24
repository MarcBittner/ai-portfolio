"""recovery.yaml: what Terraform cannot say. Promises, times measured in a drill, and what fixes cost."""

import re
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError

from . import kube
from .errors import ReadError

FILE = "recovery.yaml"


def _minutes(value: object) -> object:
    if isinstance(value, str):
        match = re.fullmatch(r"(\d{1,6}(?:\.\d{1,3})?)\s*([mhd])", value.strip())
        if match:
            return round(float(match.group(1)) * {"m": 1, "h": 60, "d": 1440}[match.group(2)])
    raise ValueError("write a time as 30m, 4h or 2d")


Minutes = Annotated[int, BeforeValidator(_minutes), Field(ge=0, le=525_600)]
Money = Annotated[float, Field(ge=0, le=1e12, allow_inf_nan=False)]

# Used when recovery.yaml leaves a time out. Each step that rests on one is marked as an estimate.
ESTIMATES = {
    "decide_to_fail_over": 60,
    "rebuild_terraform_state": 240,
    "build_network": 30,
    "build_cluster": 90,
    "scale_up_cluster": 15,
    "promote_replica": 30,
    "replica_lag": 5,
    "log_copy_delay": 15,
    "object_copy_delay": 15,
    "rebuild_image": 30,
    "edit_manifest": 15,
    "deploy_service": 15,
    "issue_certificate": 45,
    "switch_dns": 15,
    "reissue_secret": 60,
}
FIXES = {
    "database_replica": 1.5,
    "database_log_copy": 1.0,
    "backup_tag": 0.25,
    "bucket_copy": 1.0,
    "secret_copy": 0.5,
    "image_copy": 0.5,
    "region_free_manifests": 1.5,
    "recovery_cluster": 5.0,
    "recovery_certificate": 0.25,
}


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Budget(_Strict):
    engineer_days: float = Field(6, ge=0, le=1000, allow_inf_nan=False)
    usd_per_month: Money = 1500


class Promise(_Strict):
    name: str = Field(min_length=1, max_length=80)
    services: list[str] = Field(min_length=1)
    back_within: Minutes
    lose_at_most: Minutes
    contract_usd_per_year: Money = 0


class Store(_Strict):
    size_gb: float = Field(100, ge=0, le=1e7, allow_inf_nan=False)
    restore: Minutes | None = None
    copy_time: Minutes | None = Field(None, alias="copy")
    replica_usd_per_month: Money | None = None

    def restore_minutes(self) -> int:
        return self.restore if self.restore is not None else round(30 + self.size_gb * 60 / 250)

    def copy_minutes(self) -> int:
        return self.copy_time if self.copy_time is not None else round(self.size_gb * 60 / 500)


class Secret(_Strict):
    reissue: Minutes
    issued_by: str = "the issuer"


class FixCost(_Strict):
    days: float = Field(ge=0, le=1000, allow_inf_nan=False)
    usd_per_month: Money = 0


class Prices(_Strict):
    backup_usd_per_gb_month: Money = 0.095
    object_usd_per_gb_month: Money = 0.023


class Settings(_Strict):
    lost_region: str
    recovery_region: str
    people_on_shift: int = Field(2, ge=1, le=20)
    budget: Budget = Budget()
    promises: list[Promise] = Field(min_length=1, max_length=20)
    measured: dict[str, Minutes] = {}
    stores: dict[str, Store] = {}
    secrets: dict[str, Secret] = {}
    copied_older_data: dict[str, Literal["done", "planned"]] = {}
    uses: dict[str, list[str]] = {}
    fixes: dict[str, FixCost] = {}
    prices: Prices = Prices()

    def minutes(self, key: str) -> int:
        return self.measured.get(key, ESTIMATES[key])

    def store(self, name: str) -> Store:
        return self.stores.get(name) or Store()

    def fix(self, key: str) -> FixCost:
        return self.fixes.get(key) or FixCost(days=FIXES[key])


def read(text: str) -> Settings:
    documents = kube.load_all(text, FILE)
    if len(documents) != 1 or not isinstance(documents[0][1], dict):
        raise ReadError(FILE, "expected one YAML document with lost_region, recovery_region and promises")
    try:
        found = Settings.model_validate(documents[0][1])
    except ValidationError as error:
        problem = error.errors()[0]
        where = ".".join(str(p) for p in problem["loc"])
        raise ReadError(FILE, f"{where}: {problem['msg'].removeprefix('Value error, ')}") from error
    if found.lost_region == found.recovery_region:
        raise ReadError(FILE, "lost_region and recovery_region are the same")
    for section, known in (("measured", ESTIMATES), ("fixes", FIXES)):
        for key in getattr(found, section):
            if key not in known:
                raise ReadError(FILE, f"{section}.{key} is not a name this tool knows: {', '.join(known)}")
    names = [p.name for p in found.promises]
    if len(set(names)) != len(names):
        raise ReadError(FILE, "two promises have the same name")
    return found
