"""Which commands, actions and tasks are a gate, whether a finding makes them fail, and which ones deploy."""

from __future__ import annotations

import re

from .model import Atom, Control

SEVERITY = "--exit-code 1 --severity HIGH,CRITICAL"
WRAPPERS = {"sudo", "npx", "time", "env", "exec", "nice", "command", "pnpx", "bunx", "nohup"}
RUNNERS = {("poetry", "run"), ("pipenv", "run"), ("uv", "run"), ("bundle", "exec"), ("pnpm", "exec"), ("yarn", "exec"),
           ("npm", "exec"), ("python", "-m"), ("python3", "-m"), ("pdm", "run"), ("hatch", "run"), ("pnpm", "dlx")}  # fmt: skip
SUSPECT = re.compile(r"scan|sast|audit|secur|quality|trivy|snyk|sonar|semgrep|vuln", re.I)
PROD = re.compile(r"(?<![a-z])(?:prod|production|prd|live)(?![a-z])", re.I)
NOT_PROD = re.compile(r"(?<![a-z])(?:non-?prod\w*|pre-?prod\w*|staging|stage|stg|dev|develop\w*|test|tst|qa|uat|sandbox)"
                      r"(?![a-z])", re.I)  # fmt: skip
DEPLOY = re.compile(
    r"^(?:kubectl\s+(?:apply|set\s+image|replace|patch|rollout\s+restart)\b"
    r"|helm\s+(?:upgrade|install)\b|helmfile\s+(?:apply|sync)\b"
    r"|terraform\s+apply\b|ansible-playbook\b|argocd\s+app\s+(?:sync|set)\b"
    r"|aws\s+(?:ecs\s+update-service|deploy\s+create-deployment|lambda\s+update-function-code|cloudformation\s+deploy)\b"
    r"|gcloud\s+(?:\S+\s+){1,3}deploy\b|(?:cdk|serverless|sls|eb)\s+deploy\b|pulumi\s+up\b|oc\s+(?:apply|rollout)\b"
    r"|az\s+(?:webapp\s+deploy\w*|functionapp\s+deploy\w*|containerapp\s+update|deployment\s+\w+\s+create)\b"
    r"|(?:bash\s+|sh\s+)?\S*deploy\S*\.(?:sh|py|ps1)\b|(?:make|npm\s+run|yarn)\s+\S*deploy\S*)", re.I)  # fmt: skip
DEPLOY_CALL = re.compile(r"deploy|helm|kubernetes|k8s|azurewebapp|azurermwebapp|azurefunctionapp|argocd", re.I)
NOT_DEPLOY_CALL = re.compile(r"setup|login|install|lint|set-context|get-credentials", re.I)


def strip(argv: tuple[str, ...]) -> tuple[str, ...]:
    """The tool behind `sudo`, `npx`, `poetry run`, `timeout 5m` or `docker run image`."""
    argv = tuple(argv)
    for _ in range(6):
        if not argv:
            return argv
        name = argv[0].rsplit("/", 1)[-1]
        if name in WRAPPERS or re.match(r"[A-Za-z_]\w*=", argv[0]):
            argv = argv[1:]
            while argv and argv[0].startswith("-"):
                argv = argv[1:]
        elif name == "timeout" and len(argv) > 2:
            argv = argv[1:]
            while argv and argv[0].startswith("-"):
                argv = argv[1:]
            argv = argv[1:]
        elif tuple(argv[:2]) in RUNNERS:
            argv = argv[2:]
        elif name in ("docker", "podman") and argv[1:2] == ("run",):
            for i, word in enumerate(argv[2:], 2):
                image = re.fullmatch(r"(?:[\w.-]+/)*(trivy|grype|semgrep|snyk|sonar-scanner-cli|bandit)(?:[:@]\S+)?", word)
                if image:
                    tool = {"sonar-scanner-cli": "sonar-scanner"}.get(image.group(1), image.group(1))
                    rest = argv[i + 1 :]
                    argv = rest if rest and rest[0] == tool else (tool, *rest)
                    break
            else:
                return argv
        else:
            return (re.sub(r"^\./", "", name), *argv[1:])
    return argv


def _option(argv: tuple[str, ...], *names: str) -> str | None:
    for i, word in enumerate(argv):
        for name in names:
            if word == name:
                return argv[i + 1] if i + 1 < len(argv) else ""
            if word.startswith(name + "="):
                return word.split("=", 1)[1]
    return None


def _command(argv: tuple[str, ...]):
    """(gate, tool, does a finding make it fail, why not, how to change that) or None."""
    name, rest = argv[0], argv[1:]
    words = [w for w in rest if not w.startswith("-")]
    first = words[0] if words else ""
    joined = " ".join(rest)

    if name == "trivy" and first in ("image", "fs", "filesystem", "rootfs", "repo", "repository", "sbom"):
        code = _option(rest, "--exit-code")
        if code is None and _option(rest, "--config", "-c"):
            return "vulnerability", "trivy", None, "The exit code may be set in its config file.", None
        if code in (None, "0"):
            fix = ("replace", r"--exit-code[= ]0", "--exit-code 1") if code == "0" else (
                "replace", rf"(trivy\b.*?\b{first})(?=\s)", rf"\1 {SEVERITY if '--severity' not in joined else '--exit-code 1'}")
            return "vulnerability", "trivy", False, "`trivy` exits 0 when it finds something, unless --exit-code says otherwise.", fix
        return "vulnerability", "trivy", True, "", None
    if name == "grype" and rest:
        if _option(rest, "--fail-on", "-f") is None:
            return "vulnerability", "grype", False, "`grype` exits 0 when it finds something, unless --fail-on is set.", (
                "replace", r"\bgrype\b", "grype --fail-on critical")
        return "vulnerability", "grype", True, "", None
    if name == "snyk":
        if first == "code":
            return "code", "snyk code", True, "", None
        if first in ("test", "container"):
            return "vulnerability", "snyk", True, "", None
    if name in ("npm", "pnpm", "yarn") and first == "audit":
        return "vulnerability", f"{name} audit", True, "", None
    if name in ("pip-audit", "pip_audit", "osv-scanner"):
        return "vulnerability", name, True, "", None
    if name == "docker" and words[:2] == ["scout", "cves"]:
        if not {"--exit-code", "-e"} & set(rest):
            return "vulnerability", "docker scout", False, "`docker scout cves` exits 0 unless --exit-code is set.", (
                "replace", r"scout cves", "scout cves --exit-code")
        return "vulnerability", "docker scout", True, "", None
    if name in ("dependency-check", "dependency-check.sh"):
        if _option(rest, "--failOnCVSS") is None:
            return "vulnerability", "dependency-check", False, "`dependency-check` exits 0 unless --failOnCVSS is set.", (
                "replace", r"dependency-check(?:\.sh)?", r"\g<0> --failOnCVSS 7")
        return "vulnerability", "dependency-check", True, "", None

    if name == "semgrep":
        if first == "ci":
            return "code", "semgrep", True, "", None
        if first in ("login", "logout", "publish", "install-semgrep-pro", "show"):
            return None
        if "--error" not in rest:
            return "code", "semgrep", False, "`semgrep scan` exits 0 when it finds something, unless --error is set.", (
                "replace", r"\bsemgrep(?: scan)?\b", r"\g<0> --error")
        return "code", "semgrep", True, "", None
    if name == "bandit":
        if "--exit-zero" in rest:
            return "code", "bandit", False, "--exit-zero makes `bandit` exit 0 whatever it finds.", (
                "replace", r"\s*--exit-zero", "")
        return "code", "bandit", True, "", None
    if name == "gosec":
        return "code", "gosec", "-no-fail" not in rest, "-no-fail makes `gosec` exit 0 whatever it finds.", (
            "replace", r"\s*-no-fail\b", "")
    if name in ("sonar-scanner", "mvn", "mvnw", "gradle", "gradlew") and (
        name == "sonar-scanner" or any(w.startswith("sonar") or ":sonar" in w for w in words)
    ):
        wait = _option(rest, "-Dsonar.qualitygate.wait")
        if wait != "true":
            return "code", "sonar", False, "The scanner uploads its report and exits 0. It does not wait for the quality gate.", (
                "replace", r"(?:sonar-scanner|\S*sonar(?::\S+)?(?=\s|'|\"|$))", r"\g<0> -Dsonar.qualitygate.wait=true")
        return "code", "sonar", True, "", None

    if name in ("mvn", "mvnw") and {"test", "verify", "package", "install", "deploy"} & set(words):
        if re.search(r"-DskipTests(?!=false)|-Dmaven\.test\.skip(?!=false)", joined):
            return None
        ignored = "-Dmaven.test.failure.ignore" in joined and "ignore=false" not in joined
        return "tests", "maven", not ignored, "maven.test.failure.ignore lets the build pass with red tests.", (
            "replace", r"\s*-Dmaven\.test\.failure\.ignore(?:=true)?", "")
    if name in ("gradle", "gradlew") and any(w.split(":")[-1] in ("test", "check", "build") for w in words):
        return None if re.search(r"-x\s+test", joined) else ("tests", "gradle", True, "", None)
    if name in ("npm", "yarn", "pnpm", "bun"):
        script = words[1] if first == "run" and len(words) > 1 else first
        if script in ("test", "t", "tst") or script.startswith("test:"):
            return "tests", f"{name} test", True, "", None
    if name in ("pytest", "jest", "vitest", "phpunit", "rspec", "ctest", "tox", "nose2", "unittest"):
        return "tests", name, True, "", None
    if name in ("go", "cargo", "dotnet", "make", "rake", "swift", "playwright", "cypress", "newman") and first in (
        "test", "nextest", "run" if name in ("cypress", "newman") else "test"):  # fmt: skip
        return "tests", f"{name} {first}", True, "", None
    return None


ACTIONS = {
    "github/codeql-action/analyze": ("code", "CodeQL", False, "CodeQL files its findings as alerts. The job stays green."),
    "sonarsource/sonarqube-scan-action": ("code", "sonar", False, "The scan uploads its report and does not wait for the quality gate."),
    "sonarsource/sonarcloud-github-action": ("code", "sonar", False, "The scan uploads its report and does not wait for the quality gate."),
    "sonarsource/sonarqube-quality-gate-action": ("code", "sonar quality gate", True, ""),
    "semgrep/semgrep-action": ("code", "semgrep", True, ""),
    "returntocorp/semgrep-action": ("code", "semgrep", True, ""),
}
TASKS = {
    "sonarqubeanalyze": ("code", "sonar", False, "The task uploads its report and does not fail on a red quality gate."),
    "sonarqubepublish": ("code", "sonar", False, "The task shows the quality gate in the run and does not fail on a red one."),
    "sonarcloudanalyze": ("code", "sonar", False, "The task uploads its report and does not fail on a red quality gate."),
    "sonarcloudpublish": ("code", "sonar", False, "The task shows the quality gate in the run and does not fail on a red one."),
    "advancedsecurity-codeql-analyze": ("code", "CodeQL", False, "CodeQL files its findings as alerts. The job stays green."),
    "vstest": ("tests", "VSTest", True, ""),
}


def _yes(value, default: bool) -> bool:
    return default if value is None else str(value).lower() in ("true", "1", "yes")


def _action(atom: Atom):
    name = (atom.call or "").split("@")[0].lower()
    if name in ACTIONS:
        return (*ACTIONS[name], None)
    if name == "aquasecurity/trivy-action":
        code = atom.inputs.get("exit-code")
        stops = str(code or "0") != "0"
        return "vulnerability", "trivy", stops, "The trivy action passes when it finds something, unless exit-code is set.", (
            "input", "exit-code", "'1'")
    if name == "anchore/scan-action":
        stops = _yes(atom.inputs.get("fail-build"), True)
        return "vulnerability", "grype", stops, "fail-build is off, so the action passes when it finds something.", (
            "input", "fail-build", "true")
    if name.startswith("snyk/actions/"):
        return "vulnerability", "snyk", True, "", None
    return None


def _task(atom: Atom):
    name = (atom.call or "").split("@")[0].lower()
    if name in TASKS:
        return (*TASKS[name], None)
    if name == "snyksecurityscan":
        stops = _yes(atom.inputs.get("failOnIssues"), True)
        return "vulnerability", "snyk", stops, "failOnIssues is off, so the task passes when it finds something.", (
            "input", "failOnIssues", "true")
    if name == "dotnetcorecli" and atom.inputs.get("command") == "test":
        return "tests", "dotnet test", True, "", None
    if name == "maven" and re.search(r"\b(?:test|verify|package|install)\b", str(atom.inputs.get("goals", "package"))):
        return "tests", "maven", True, "", None
    if name == "npm" and re.match(r"(?:run )?test\b", str(atom.inputs.get("customCommand", ""))):
        return "tests", "npm test", True, "", None
    if name == "manualvalidation":
        stops = str(atom.inputs.get("onTimeout") or "reject").lower() != "resume"
        return "approval", "ManualValidation", stops, "onTimeout is `resume`: when nobody answers, the release goes on.", (
            "input", "onTimeout", "reject")
    return None


def _template(atom: Atom):
    name = atom.call or ""
    if "SAST" in name:
        return "code", "SAST template", False, "The template's jobs have allow_failure on. They report and never stop.", None
    if re.search(r"(?:Dependency|Container)-Scanning", name):
        return "vulnerability", "scan template", False, "The template's jobs have allow_failure on. They report and never stop.", None
    return None


def _jenkins(atom: Atom):
    if atom.call == "input":
        return "approval", "input", True, "", None
    if atom.call == "waitForQualityGate":
        stops = atom.inputs.get("abortPipeline") is True
        why = "Without abortPipeline: true the step only looks at the quality gate."
        if atom.inputs.get("kept as"):
            why = "The result is kept in a variable, and no line stops the build with it."
        return "code", "sonar quality gate", stops, why, (
            "replace", r"waitForQualityGate(?:\(\))?(?:\s*\(?abortPipeline:\s*false\)?)?", "waitForQualityGate abortPipeline: true")
    return None


def control(atom: Atom, system: str, commands: dict[str, list[str]]) -> Control | None:
    found = None
    if atom.argv:
        argv = strip(atom.argv)
        for gate, prefixes in commands.items():
            if any(" ".join(argv).startswith(p) or atom.text.startswith(p) for p in prefixes):
                found = (gate, argv[0], True, "", None)
        if not found and argv:
            found = _command(argv)
    elif system == "github":
        found = _action(atom)
    elif system == "azure":
        found = _task(atom)
    elif system == "gitlab":
        found = _template(atom)
    elif system == "jenkins":
        found = _jenkins(atom)
    if not found:
        return None
    gate, tool, stops, why, fix = found
    return Control(gate, atom.line, tool, stops, why if stops is not True else "", atom.id, None, fix)


def suspect(atom: Atom) -> bool:
    """It is named like a scan, and the tool does not know it."""
    if atom.argv:
        argv = strip(atom.argv)
        if not argv:
            return False
        own = argv[0] in ("make", "npm", "yarn", "pnpm", "bash", "sh", "just", "task") or "/" in atom.argv[0]
        return own and bool(SUSPECT.search(" ".join(argv[:3])))
    return bool(SUSPECT.search(atom.call or "")) and "upload" not in (atom.call or "")


def _verb_first(argv: tuple[str, ...]) -> tuple[str, ...]:
    """`helm --kube-context prod upgrade x` as `helm upgrade x`."""
    if argv and argv[0] in ("kubectl", "helm", "terraform", "argocd"):
        for i, word in enumerate(argv[1:8], 1):
            if word in ("apply", "set", "replace", "patch", "rollout", "upgrade", "install", "app"):
                return (argv[0], *argv[i:])
    return argv


def deploys(atom: Atom) -> bool:
    if atom.argv:
        text = " ".join(_verb_first(strip(atom.argv)))
        return bool(DEPLOY.match(text)) and "--dry-run" not in text and not re.search(r"\s--check\b", text)
    return bool(atom.call and DEPLOY_CALL.search(atom.call) and not NOT_DEPLOY_CALL.search(atom.call))


def is_prod(text: str) -> bool | None:
    """True for production, False for another environment, None when the text names none."""
    if PROD.search(NOT_PROD.sub("", text)):
        return True
    return False if NOT_PROD.search(text) else None
