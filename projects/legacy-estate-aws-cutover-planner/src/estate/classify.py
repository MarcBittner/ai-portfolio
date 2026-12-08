"""Host -> AWS target. Rules decide; the model only reads notes for hosts the rules cannot place,
and its answer is accepted only if it is one of the allowed targets."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .model import Host

TARGETS = ("ec2", "ecs", "rds", "emr", "redshift", "sagemaker", "efs", "elasticache", "manual-review")

ROLE_TARGET = {"db": "rds", "cache": "elasticache", "bigdata": "emr", "warehouse": "redshift", "ml": "sagemaker",
               "file": "efs", "jenkins": "ec2", "monitoring": "ec2", "batch": "ec2"}
RDS_ENGINES = {"mysql", "postgres", "mariadb", "oracle", "sqlserver"}

NOTE_HINTS = (
    ("hadoop", "emr"), ("spark", "emr"), ("hive", "emr"), ("olap", "redshift"), ("warehouse", "redshift"),
    ("data mart", "redshift"), ("gpu", "sagemaker"), ("model training", "sagemaker"), ("notebook", "sagemaker"),
    ("nfs", "efs"), ("shared files", "efs"), ("redis", "elasticache"), ("memcached", "elasticache"),
    ("docker", "ecs"), ("container", "ecs"), ("postgres", "rds"), ("mysql", "rds"), ("database", "rds"),
    ("cron", "ec2"), ("windows service", "ec2"), ("batch", "ec2"),
)


@dataclass
class Placement:
    host: str
    target: str
    source: str
    reason: str
    tier: str = ""
    label: str = ""


def by_notes(notes: str) -> str | None:
    low = notes.lower()
    for word, target in NOTE_HINTS:
        if re.search(rf"\b{re.escape(word)}\b", low):
            return target
    return None


def by_rules(h: Host) -> Placement | None:
    if h.role in ("web", "app"):
        container = bool(re.search(r"\b(docker|container)", h.notes.lower()))
        win = h.os.lower().startswith("win")
        if container and not win:
            return Placement(h.id, "ecs", "rule", "containerised app on Linux runs on ECS Fargate")
        return Placement(h.id, "ec2", "rule", "VM-shaped app lifted to EC2 first; containerise later")
    if h.role == "db":
        if h.engine in RDS_ENGINES:
            return Placement(h.id, "rds", "rule", f"{h.engine} is an RDS engine")
        return None
    if h.role in ROLE_TARGET:
        return Placement(h.id, ROLE_TARGET[h.role], "rule", f"role {h.role} maps to {ROLE_TARGET[h.role]}")
    return None


def fallback(h: Host) -> Placement:
    hint = by_notes(h.notes)
    if hint:
        return Placement(h.id, hint, "keywords", f"keyword in notes points to {hint}")
    return Placement(h.id, "manual-review", "none", "rules and notes cannot place this host; a person decides")


def place(h: Host, ask=None) -> Placement:
    """`ask(host) -> (answer, tier, label)` is the model; None means offline.

    The model is a second reader of the notes, never the last word: a keyword hit that the model
    contradicts wins, and a bare "ec2" or "ecs" with no supporting evidence is a guess, so it goes to a person.
    """
    p = by_rules(h)
    if p:
        return p
    hint = by_notes(h.notes)
    if ask is None:
        return fallback(h)
    try:
        answer, tier, label = ask(h)
    except Exception as exc:  # network and parse failures all end in the keyword fallback
        fb = fallback(h)
        fb.label = f"model unreachable ({type(exc).__name__}): keyword fallback"
        return fb
    word = answer.strip().lower().split()[0].strip(".,:;\"'") if answer.strip() else ""
    if tier == "offline" or word not in TARGETS:
        fb = fallback(h)
        fb.tier = tier or "offline"
        fb.label = label or ("gateway offline tier: keyword fallback" if tier == "offline" else "model answer not usable")
        if tier != "offline":
            fb.label += ": answer not usable, keyword fallback"
        return fb
    if hint:
        if word == hint:
            return Placement(h.id, hint, "model+keywords", f"model and the notes keyword agree on {hint}", tier, label)
        return Placement(h.id, hint, "keywords", f"notes keyword says {hint}; model said {word}, keyword wins", tier, label)
    if word in ("ec2", "ecs", "manual-review"):
        return Placement(h.id, "manual-review", "none", f"no evidence in the notes; model guessed {word}, a person decides",
                         tier, label)
    return Placement(h.id, word, "model", "no keyword matched; model read the notes, answer is an allowed target", tier, label)
