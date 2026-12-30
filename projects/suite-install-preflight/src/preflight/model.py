from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Environment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    platform: Literal["on-prem", "private-cloud", "ibm-cloud", "azure", "aws"]
    source: Literal["new", "Maximo 7.6.1", "MAS 8"]
    ocp: Literal["4.12", "4.14", "4.16", "4.17", "4.18"]
    workers: int = Field(ge=1, le=60)
    vcpu: int = Field(ge=4, le=128)
    ram_gb: int = Field(ge=16, le=1024)
    zones: int = Field(ge=1, le=3)
    apps: list[Literal["manage", "monitor", "health", "predict", "mobile"]] = Field(min_length=1, max_length=5)
    users: int = Field(ge=1, le=20000)
    rwo: bool
    rwx: bool
    database: Literal["db2-11.5", "oracle-19c", "sqlserver-2022", "sqlserver-2017"]
    db_utf8: bool
    db_tls: bool
    kafka_brokers: int = Field(ge=0, le=30)
    kafka_tls: bool
    cert_days: int = Field(ge=0, le=3650)
    wildcard_dns: bool
    identity: Literal["saml", "ldap", "local"]
    backup_hours: int = Field(ge=1, le=720)
    rpo_hours: int = Field(ge=1, le=720)
    restore_test_days: int | None = Field(None, ge=0, le=3650)
    monitoring: bool
    rehearsed: bool
