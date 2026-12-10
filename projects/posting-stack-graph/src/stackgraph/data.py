"""Synthetic job posts (every company is invented) loaded into SQLite with a pre-aggregated rollup."""

from __future__ import annotations

import random
import sqlite3
import sys

from .extract import SIGNALS, signals, technologies

PREFIX = ["North", "Blue", "Iron", "Maple", "Quartz", "Harbor", "Cedar", "Summit", "Copper", "Lumen", "Drift", "Alder"]
SUFFIX = ["wind Logistics", " Health", "gate Bank", "line Retail", " Robotics", " Insurance", "field Energy", " Media", " Foods", "works"]
ROLES = ["Backend Engineer", "Data Engineer", "ML Engineer", "Platform Engineer", "Fullstack Engineer", "Revenue Operations Analyst"]
STACKS = [
    ["Python", "FastAPI", "PostgreSQL", "GCP", "Cloud Run", "React", "TypeScript"],
    ["Go", "Kubernetes", "AWS", "PostgreSQL", "TypeScript"],
    ["Python", "Spark", "Snowflake", "AWS", "Prefect"],
    ["Python", "PyTorch", "vLLM", "Kubernetes", "GCP"],
    ["Salesforce", "Snowflake", "Python", "React"],
]
ALIASES = {"PostgreSQL": ["PostgreSQL", "Postgres"], "Go": ["Go", "Golang"], "Kubernetes": ["Kubernetes", "K8s"],
           "GCP": ["GCP", "Google Cloud"], "AWS": ["AWS", "Amazon Web Services"], "Salesforce": ["Salesforce", "SFDC"]}
PROJECTS = {
    "genai": ["We are building our first generative AI assistant for customers.", "You will ship LLM-powered search."],
    "cloud_migration": ["We are migrating our billing systems to the cloud this year.", "This team is moving legacy services to AWS."],
    "data_platform": ["You will help us rebuild the core data platform.", "We are replacing a decade-old data warehouse."],
}
NOISE = ["You love our go-to-market motion.", "You react quickly when things break.", "We want people who spark ideas.",
         "Go above and beyond for customers.", "Familiarity with a snowflake schema helps.", "Benefits include dental and a 401k."]
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]
POSTS = 30_000

SCHEMA = """
CREATE TABLE companies(id INTEGER PRIMARY KEY, name TEXT);
CREATE TABLE posts(id INTEGER PRIMARY KEY, company_id INTEGER, month TEXT, title TEXT, body TEXT);
CREATE TABLE mentions(post_id INTEGER, company_id INTEGER, tech TEXT, as_written TEXT, start INTEGER, stop INTEGER);
CREATE TABLE post_signals(post_id INTEGER, signal TEXT);
CREATE TABLE rollup(signal TEXT, company_id INTEGER, tech TEXT, posts INTEGER);
"""


def make_post(rng: random.Random, stack: list[str], project: str | None) -> str:
    used = rng.sample(stack, rng.randint(2, min(4, len(stack))))
    names = [rng.choice(ALIASES.get(t, [t])) for t in used]
    parts = [f"We use {', '.join(names[:-1])} and {names[-1]} every day."]
    if project and rng.random() < 0.55:
        parts.append(rng.choice(PROJECTS[project]))
    parts += rng.sample(NOISE, 2)
    rng.shuffle(parts)
    return " ".join(parts)


def build(path: str, posts: int = POSTS, seed: int = 7) -> None:
    rng = random.Random(seed)
    names = [p + s for p in PREFIX for s in SUFFIX]
    profile = [(rng.choice(STACKS), rng.choice([None, *SIGNALS]), rng.random() ** 2 + 0.1) for _ in names]
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO companies VALUES(?,?)", list(enumerate(names, 1)))
    owners = rng.choices(range(len(names)), weights=[p[2] for p in profile], k=posts)
    for pid, i in enumerate(owners, 1):
        stack, project, _ = profile[i]
        body = make_post(rng, stack, project)
        db.execute("INSERT INTO posts VALUES(?,?,?,?,?)", (pid, i + 1, rng.choice(MONTHS), rng.choice(ROLES), body))
        db.executemany(
            "INSERT INTO mentions VALUES(?,?,?,?,?,?)",
            [(pid, i + 1, h["name"], h["as_written"], h["start"], h["end"]) for h in technologies(body)[0]],
        )
        db.executemany("INSERT INTO post_signals VALUES(?,?)", [(pid, s["kind"]) for s in signals(body)])
    db.executescript("""
        CREATE INDEX mentions_company_tech ON mentions(company_id, tech, post_id);
        CREATE INDEX signals_signal ON post_signals(signal, post_id);
        INSERT INTO rollup SELECT 'all', company_id, tech, COUNT(*) FROM mentions GROUP BY company_id, tech;
        INSERT INTO rollup SELECT s.signal, m.company_id, m.tech, COUNT(*)
          FROM post_signals s JOIN mentions m ON m.post_id = s.post_id GROUP BY s.signal, m.company_id, m.tech;
        CREATE INDEX rollup_signal ON rollup(signal, tech, company_id);
        ANALYZE;
    """)
    db.commit()
    db.close()


if __name__ == "__main__":
    build(sys.argv[1])
