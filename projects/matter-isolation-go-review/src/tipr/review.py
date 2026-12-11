"""Deterministic PR security review: diff parsing, class rules, review-tier routing."""
import re
from dataclasses import dataclass, field

TENANT_KEYS = ("orgId", "tenantId", "workspaceId", "organizationId")
TENANT_TABLES = {"notebook", "project", "connection", "run", "secret", "dataApp", "member", "export"}
GO_TENANT_COL = "tenant_id"
GO_TENANT_TABLES = {"matters", "exhibits", "rulings", "awards", "filings", "parties"}
SENSITIVE_PATH = re.compile(r"auth|permission|tenan|matter|secret|agent|sandbox|resolvers|connection|rbac|exec|audit|keys?/", re.I)

CLASSES = {
    "TENANT": ("Cross-tenant object access", "critical",
               "Data access keyed by a caller-supplied id with no tenant key in the filter.",
               "Query through the tenant-scoped client (ctx.scoped) or add the org id to the filter."),
    "AUTHZ": ("Missing authorization on a mutation", "high",
              "A state-changing resolver with no role or permission check in the change.",
              "Wrap the resolver in requireRole(...) so the default is deny."),
    "SQLI": ("SQL built by string interpolation", "high",
             "Caller input is concatenated into a SQL string.",
             "Use a parameterized query ($1 placeholders)."),
    "EXEC": ("Untrusted input reaches code execution", "critical",
             "User-supplied code or arguments are passed to eval, exec or a shell.",
             "Run it through runInSandbox(): separate process, no network, no secrets, resource limits."),
    "SECRET_LOG": ("Credential written to logs", "medium",
                   "A token, key or password is passed to a logger.",
                   "Log an id or a redact(...) value, never the credential."),
    "SSRF": ("Server-side request to a caller-supplied URL", "high",
             "An outbound request uses a URL from the caller with no host allowlist.",
             "Resolve the host and check it with isAllowedHost() before the request; block private ranges."),
    "AGENT_TOOL": ("Agent tool chosen by the model with no permission check", "high",
                   "A tool call produced by the model is dispatched without checking the session's grants.",
                   "Dispatch only through canUseTool(session, tool, args); default deny."),
    "RAG_TENANT": ("Retrieval for an agent prompt without a tenant filter", "critical",
                   "A vector search feeds a prompt and is not restricted to the caller's org.",
                   "Pass the org id as a mandatory filter or namespace on every retrieval."),
}
ORDER = ["critical", "high", "medium", "low"]


@dataclass
class Line:
    no: int
    kind: str
    text: str


@dataclass
class DiffFile:
    path: str
    lines: list[Line] = field(default_factory=list)

    @property
    def blob(self) -> str:
        return "\n".join(ln.text for ln in self.lines)

    def added(self):
        return [ln for ln in self.lines if ln.kind == "+"]


def parse_diff(diff: str) -> list[DiffFile]:
    files: list[DiffFile] = []
    cur: DiffFile | None = None
    no = 0
    for raw in diff.splitlines():
        if raw.startswith("+++ "):
            cur = DiffFile(raw[4:].removeprefix("b/").strip())
            files.append(cur)
        elif raw.startswith("--- ") or raw.startswith("diff "):
            continue
        elif raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            no = int(m.group(1)) if m else 1
        elif cur is not None and raw[:1] in ("+", " "):
            cur.lines.append(Line(no, raw[0], raw[1:]))
            no += 1
    return files


def _has(blob: str, pattern: str) -> bool:
    return re.search(pattern, blob) is not None


DB_CALL = re.compile(r"(?:\bctx\.db|\bprisma|\bdb)\.(\w+)\.(find\w+|update\w*|delete\w*|count|upsert)\(")
WHERE = re.compile(r"where:\s*\{([^{}]*)\}")


def db_calls(f: DiffFile):
    """Yield (line, table, op, where_body_or_None) for DB calls that start on an added line."""
    blob = f.blob
    starts = [0]
    for ln in f.lines:
        starts.append(starts[-1] + len(ln.text) + 1)
    for m in DB_CALL.finditer(blob):
        idx = max(i for i, s in enumerate(starts) if s <= m.start())
        line = f.lines[idx]
        if line.kind != "+":
            continue
        w = WHERE.search(blob, m.end(), m.end() + 400)
        yield line, m.group(1), m.group(2), (w.group(1) if w else None)


GO_CALL = re.compile(r"\.(QueryRowContext|QueryContext|ExecContext|QueryRow|Query|Exec)\(\s*(?:ctx,\s*)?\"([^\"]*)\"")
GO_TABLE = re.compile(r"(?i)\b(?:FROM|UPDATE|INTO)\s+(\w+)")


def go_calls(f: DiffFile):
    """Yield (line, table, op, where_or_None) for Go database/sql calls with a literal query on an added line."""
    for ln in f.added():
        m = GO_CALL.search(ln.text)
        if not m:
            continue
        sql = m.group(2)
        t = GO_TABLE.search(sql)
        if not t:
            continue
        w = re.search(r"(?i)\bWHERE\b(.*)$", sql)
        yield ln, t.group(1), sql.split()[0].lower(), (w.group(1).strip() if w else None)


def detect(f: DiffFile, context: bool = True) -> list[dict]:
    """context=False is the keyword-scanner baseline: same patterns, no mitigation awareness."""
    out: list[dict] = []
    blob = f.blob

    def add(cls, line, **kw):
        out.append({"cls": cls, "file": f.path, "line": line.no, "evidence": line.text.strip(), **kw})

    for line, table, op, where in db_calls(f):
        if table not in TENANT_TABLES:
            continue
        scoped = where is not None and any(k in where for k in TENANT_KEYS)
        if not (scoped and context):
            add("TENANT", line, table=table, op=op, mitigated=scoped)

    for line, table, op, where in go_calls(f):
        if table not in GO_TENANT_TABLES:
            continue
        scoped = where is not None and GO_TENANT_COL in where
        if not (scoped and context):
            add("TENANT", line, table=table, op=op, mitigated=scoped)

    authz_ok = _has(blob, r"requireRole\(|requirePermission\(|authorize\(|canAccess\(|@auth")
    if re.search(r"resolvers|mutations", f.path):
        for ln in f.added():
            if re.match(r"\s*(?:async\s+)?(?:create|update|delete|share|invite|grant|revoke|set|publish|remove)\w*\s*[:(]", ln.text) \
                    and not (authz_ok and context):
                add("AUTHZ", ln)

    for ln in f.added():
        t = ln.text
        if re.search(r"(?:query|raw|\$queryRawUnsafe|execute|sql)\w*\(\s*(?:`[^`]*\$\{|[\"'][^\"']*[\"']\s*\+|f[\"'])", t) \
                or re.search(r"fmt\.Sprintf\(\s*\"(?i:SELECT|UPDATE|DELETE|INSERT)[^\"]*%[sv]", t):
            add("SQLI", ln)
        if re.search(r"\b(?:eval|execSync|exec|spawn|spawnSync)\(|new Function\(|vm\.run\w*\(|exec\.Command(?:Context)?\(|shell\s*=\s*True", t) \
                and re.search(r"args\.|input\.|code|cell|source|req\.|user|Args|Input|Req", t) \
                and not (context and _has(blob, r"runInSandbox\(|nsjail|gvisor")):
            add("EXEC", ln)
        if re.search(r"(?:console\.log|logger\.\w+|log\.\w+)\(.*\b(?:token|apiKey|api_key|secret|password|credentials?|authorization|bearer)\b", t, re.I) \
                and not (context and "redact(" in t):
            add("SECRET_LOG", ln)
        if re.search(r"\b(?:fetch|axios(?:\.\w+)?|got|requests\.(?:get|post)|urlopen|http\.Get|http\.Post|http\.Head)\(\s*[^\"'`\s)]", t) \
                and not (context and _has(blob, r"isAllowedHost\(|ALLOWED_HOSTS|allowlist|validateOutboundUrl\(")):
            add("SSRF", ln)
        if re.search(r"\b(?:runTool|callTool|dispatchTool|invokeTool)\(|tools\[[^\]]*(?:toolCall|call|completion|llm|model|message)[^\]]*\]", t) \
                and not (context and _has(blob, r"allowedTools|canUseTool\(|toolPermissions|permissions\.has\(")):
            add("AGENT_TOOL", ln)
        m = re.search(r"\b(?:vectorStore|vectors|embeddings|retriever)\.(?:search|query|similaritySearch)\(", t)
        if m:
            i = blob.find(t.strip())
            window = blob[i:i + 300] if i >= 0 else t
            if not (context and re.search(r"orgId|tenantId|namespace", window)):
                add("RAG_TENANT", ln)

    for o in out:
        title, sev, why, fix = CLASSES[o["cls"]]
        o.update(title=title, severity=sev, why=why, fix=fix)
    return out


def tier(findings: list[dict], files: list[DiffFile]) -> dict:
    crit = [f for f in findings if f["severity"] in ("critical", "high")]
    if crit:
        return {"tier": "Security review required", "reason": f"{len(crit)} critical or high finding(s): {', '.join(sorted({f['cls'] for f in crit}))}"}
    if findings:
        return {"tier": "Developer fix, security spot-check", "reason": "medium-severity finding only"}
    sens = [f.path for f in files if SENSITIVE_PATH.search(f.path)]
    if sens:
        return {"tier": "Checklist review", "reason": "touches security-sensitive paths (" + ", ".join(sens) + ") with no finding"}
    return {"tier": "Self-serve", "reason": "no finding, no security-sensitive path"}


def review(diff: str, context: bool = True) -> dict:
    files = parse_diff(diff)
    findings: list[dict] = []
    for f in files:
        findings += detect(f, context)
    for i, f in enumerate(sorted(findings, key=lambda x: (ORDER.index(x["severity"]), x["file"], x["line"])), 1):
        f["fid"] = f"F{i}"
    findings.sort(key=lambda x: x["fid"])
    return {"files": [f.path for f in files], "findings": findings, **tier(findings, files)}


def fallback_summary(r: dict) -> str:
    if not r["findings"]:
        return f"No finding. Tier: {r['tier']} ({r['reason']})."
    parts = [f"{f['fid']} {f['cls']} at {f['file']}:{f['line']}" for f in r["findings"]]
    return f"{len(parts)} finding(s): " + "; ".join(parts) + f". Tier: {r['tier']}."


def build_prompt(r: dict) -> tuple[str, str]:
    system = ("You are a security reviewer writing a two-sentence comment for the developer of a pull request. "
              "Mention only the finding classes and files listed. Do not invent findings.")
    lines = "\n".join(f"{f['fid']} {f['cls']} {f['file']}:{f['line']} {f['title']}" for f in r["findings"])
    return system, f"Findings:\n{lines}\nTier: {r['tier']}. Write the comment."


def verify_narration(text: str, r: dict) -> tuple[bool, str]:
    classes = {f["cls"] for f in r["findings"]}
    fids = {f["fid"] for f in r["findings"]}
    bad = [c for c in re.findall(r"\b(" + "|".join(CLASSES) + r")\b", text) if c not in classes]
    bad += [x for x in re.findall(r"\bF\d+\b", text) if x not in fids]
    bad += [p for p in re.findall(r"[\w./-]+\.(?:ts|py|tsx|go)\b", text) if p not in r["files"]]
    if bad:
        return False, "cites something not in the review: " + ", ".join(sorted(set(bad)))
    if not any(c in text for c in classes) and not any(f in text for f in fids):
        return False, "does not name any computed finding"
    return True, "every class, id and file named exists in the computed review"
