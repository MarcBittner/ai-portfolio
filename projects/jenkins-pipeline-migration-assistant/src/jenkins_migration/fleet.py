"""A synthetic fleet of Jenkinsfiles, converted by the same code, to plan migration waves. Each job records the features it was built from (ground truth for the eval)."""

import random
from collections import Counter

from jenkins_migration import diff, jenkins

N_JOBS = 120
HOURS = {"auto": 0.5, "assisted": 3.0, "manual": 8.0}
BUILD = {"maven": ("mvn -B package", "mvn -B test"), "npm": ("npm ci && npm run build", "npm test -- --ci"), "gradle": ("./gradlew assemble", "./gradlew test"),
         "pip": ("pip install -e .", "pytest -q"), "go": ("go build ./...", "go test ./...")}
TEAMS = ["billing", "orders", "search", "identity", "catalog", "notifications", "reports", "checkout", "inventory", "pricing"]
FEATURES = {"shared-lib": 0.15, "downstream": 0.12, "groovy": 0.18, "sonar": 0.22, "cron": 0.15, "approval": 0.22, "parallel": 0.3, "docker-agent": 0.3, "creds": 0.4, "curl-pipe": 0.07,
            "prod-no-approval": 0.06, "scan": 0.25, "branch-rule": 0.35, "slack": 0.3}
MANUAL_FEATURES = {"shared-lib": "SHARED-LIB", "downstream": "DOWNSTREAM-JOB", "groovy": "GROOVY-SCRIPT", "sonar": "PLUGIN-SONAR"}


def _file(rng: random.Random, tool: str, feats: set[str]) -> str:
    b, t = BUILD[tool]
    agent = "agent { docker { image 'maven:3.9.6-eclipse-temurin-17' } }" if "docker-agent" in feats else "agent any"
    L = []
    if "shared-lib" in feats:
        L.append("@Library('team-pipeline-utils') _")
    L += ["pipeline {", f"  {agent}"]
    if "creds" in feats:
        L += ["  environment {", "    API_TOKEN = credentials('svc-api-token')", "  }"]
    if "cron" in feats:
        L += ["  triggers { cron('H 3 * * *') }"]
    L += ["  stages {", "    stage('Build') {", "      steps {", f"        sh '{b}'", "      }", "    }"]
    if "parallel" in feats:
        L += ["    stage('Verify') {", "      parallel {", "        stage('Unit') {", "          steps {", f"            sh '{t}'", "          }", "        }", "        stage('Lint') {", "          steps {", "            sh 'make lint'", "          }", "        }", "      }", "    }"]
    else:
        L += ["    stage('Test') {", "      steps {", f"        sh '{t}'", "      }", "    }"]
    if "sonar" in feats:
        L += ["    stage('Quality') {", "      steps {", "        withSonarQubeEnv('sonar') {", "          sh 'make sonar'", "        }", "      }", "    }"]
    if "scan" in feats:
        L += ["    stage('Scan') {", "      steps {", "        sh 'trivy fs .'", "      }", "    }"]
    if "groovy" in feats:
        L += ["    stage('Version') {", "      steps {", "        script {", "          env.V = sh(script: 'git describe', returnStdout: true)", "        }", "      }", "    }"]
    if "downstream" in feats:
        L += ["    stage('Trigger') {", "      steps {", "        build job: 'integration-suite'", "      }", "    }"]
    if "curl-pipe" in feats:
        L += ["    stage('Tooling') {", "      steps {", "        sh 'curl -sL https://tools.example.org/setup | sh'", "      }", "    }"]
    when = "      when { branch 'main' }" if "branch-rule" in feats else ""
    inp = ["      input {", "        message 'Deploy?'", "        submitter 'ops'", "      }"] if "approval" in feats else []
    if "prod-no-approval" in feats:
        inp, when = [], ""
    name = "Deploy production" if "prod-no-approval" in feats else "Deploy"
    L += [f"    stage('{name}') {{"] + ([when] if when else []) + inp + ["      steps {", "        sh 'kubectl apply -f k8s/'", "      }", "    }"]
    L += ["  }"]
    if "slack" in feats:
        L += ["  post {", "    failure {", "      slackSend message: 'build failed'", "    }", "  }"]
    L += ["}"]
    return "\n".join(L) + "\n"


def jobs() -> list[dict]:
    rng = random.Random(20261208)
    out = []
    for i in range(N_JOBS):
        feats = {f for f, p in FEATURES.items() if rng.random() < p}
        if "prod-no-approval" in feats:
            feats.discard("approval")
            feats.discard("branch-rule")
        tool = rng.choice(list(BUILD))
        name = f"{rng.choice(TEAMS)}-{tool}-{i:03d}"
        text = _file(rng, tool, feats)
        out.append({"id": i, "name": name, "tool": tool, "features": sorted(feats), "text": text})
    return out


_cache: dict = {}


def analyse() -> dict:
    if "r" in _cache:
        return _cache["r"]
    rows = []
    blockers: Counter = Counter()
    for job in jobs():
        j = jenkins.parse(job["text"])
        from jenkins_migration import harness
        d = diff.compare(j, harness.convert(j, job["name"], False))
        n_manual = len({(m["id"], m["where"]) for m in d["manual"]})
        total = sum(1 for r in d["rows"] if r["aspect"] == "cmd") + n_manual
        pct = round(100 * (1 - n_manual / total), 1) if total else 100.0
        klass = "manual" if n_manual >= 3 or d["counts"]["lost"] else "assisted" if n_manual else "auto"
        for m in {x["id"] for x in d["manual"]}:
            blockers[m] += 1
        rows.append({"id": job["id"], "name": job["name"], "tool": job["tool"], "converted_pct": pct, "class": klass, "blockers": sorted({m["id"] for m in d["manual"]}),
                     "security": sorted({f["id"] for f in d["findings"] if f["id"] != "SEC-NO-SCAN"}), "no_scan": any(f["id"] == "SEC-NO-SCAN" for f in d["findings"]),
                     "lost": d["counts"]["lost"], "detected_manual": sorted({m["id"] for m in d["manual"]}), "truth": job["features"]})
    classes = Counter(r["class"] for r in rows)
    waves = [{"wave": 1, "title": "Auto-convert and review", "class": "auto", "jobs": classes["auto"], "hours": classes["auto"] * HOURS["auto"]},
             {"wave": 2, "title": "Convert, then resolve the listed items", "class": "assisted", "jobs": classes["assisted"], "hours": classes["assisted"] * HOURS["assisted"]},
             {"wave": 3, "title": "Redesign with the team", "class": "manual", "jobs": classes["manual"], "hours": classes["manual"] * HOURS["manual"]}]
    summary = {"jobs": len(rows), "classes": dict(classes), "avg_converted_pct": round(sum(r["converted_pct"] for r in rows) / len(rows), 1), "lost_total": sum(r["lost"] for r in rows),
               "jobs_without_scan": sum(r["no_scan"] for r in rows), "jobs_with_security_findings": sum(bool(r["security"]) for r in rows),
               "top_blockers": blockers.most_common(), "waves": waves, "total_hours": sum(w["hours"] for w in waves)}
    _cache["r"] = {"summary": summary, "jobs": rows,
                   "note": "120 generated Jenkinsfiles, not a real customer fleet. Effort hours are assumptions (0.5 / 3 / 8 hours per job by class), shown so a plan can be argued with, not measured."}
    return _cache["r"]


def text_of(job_id: int) -> str:
    return jobs()[job_id]["text"]
