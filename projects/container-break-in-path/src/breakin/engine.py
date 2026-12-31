"""What someone who runs code in one container can reach, and which lines let them.

Facts are things the intruder holds: a running container, an account's token, a
secret's contents, the AWS role. Each new fact records the move and the line that
gave it, so a way to the data is read back from its last fact.
"""

from dataclasses import dataclass, field
from fnmatch import fnmatchcase

from .files import Map, Shop, ShopError

NAMESPACE = "shop"
STARTS = ["storefront", "report-mailer", "image-resizer", "orders-api"]
DATABASE, DB_PORT, DB_LOGIN = "orders-db", 5432, "orders-db-login"
BACKUP_OBJECT = "arn:aws:s3:::made-up-shop-db-backups/2026.dump"
ROLE_NOTE = "eks.amazonaws.com/role-arn"
TOKEN_SECRET = "kubernetes.io/service-account-token"
WORKLOAD_KINDS = [("", "pods"), ("batch", "jobs"), ("batch", "cronjobs"), ("apps", "deployments"),
                  ("apps", "daemonsets"), ("apps", "statefulsets"), ("apps", "replicasets")]

K8S = "https://kubernetes.io/docs/"
EKS = "https://docs.aws.amazon.com/eks/latest/userguide/"
SOURCES = {
    "start": ("Kubernetes: service accounts", K8S + "concepts/security/service-accounts/"),
    "token": ("Kubernetes: the token mounted into a pod",
              K8S + "tasks/configure-pod-container/configure-service-account/"
              "#opt-out-of-api-credential-automounting"),
    "own-secret": ("Kubernetes: how a pod uses a Secret",
                   K8S + "concepts/configuration/secret/#using-a-secret"),
    "read-secret": ("Kubernetes: listing secrets",
                    K8S + "concepts/security/rbac-good-practices/#listing-secrets"),
    "secret-token": ("Kubernetes: ServiceAccount token Secrets",
                     K8S + "concepts/configuration/secret/#serviceaccount-token-secrets"),
    "new-pod": ("Kubernetes: workload creation",
                K8S + "concepts/security/rbac-good-practices/#workload-creation"),
    "cloud-token": ("AWS: how a pod gets its role's token", EKS + "pod-configuration.html"),
    "assume-role": ("AWS: assign IAM roles to Kubernetes accounts",
                    EKS + "associate-service-account-role.html"),
    "backups": ("AWS: IAM roles for service accounts", EKS + "iam-roles-for-service-accounts.html"),
    "database": ("Kubernetes: network policies",
                 K8S + "concepts/services-networking/network-policies/#the-two-sorts-of-pod-isolation"),
}


# ---- what the files allow -------------------------------------------------

def _matches(values, wanted):
    return "*" in values or wanted in values


def grants(shop: Shop, account: str, verb: str, group: str, resource: str, name: str = ""):
    """The role rules that allow this request, as (role name, rule)."""
    for subject, role, _ in shop.bindings:
        if subject != account or role not in shop.roles:
            continue
        for rule in shop.roles[role]["rules"]:
            names = rule.get("resourceNames")
            if (_matches(rule["apiGroups"], group) and _matches(rule["resources"], resource)
                    and _matches(rule["verbs"], verb) and (not names or name in names)):
                yield role, rule


def allows(shop, account, verb, group, resource, name="") -> bool:
    return next(grants(shop, account, verb, group, resource, name), None) is not None


def _selects(selector, labels):
    return all(labels.get(k) == v for k, v in selector.items())


def _direction(shop, labels, peer, direction, port):
    """(allowed, line that decided it) for one side of a connection."""
    title = direction.capitalize()
    applying = [p for p in shop.policies if title in p["types"] and _selects(p["selects"], labels)]
    if not applying:
        return True, 0
    for policy in applying:
        for rule in policy[direction]:
            if rule["ports"] and port not in rule["ports"]:
                continue
            if not rule["peers"]:
                return True, rule["line"]
            for selector, line in rule["peers"]:
                if peer is not None and _selects(selector, peer):
                    return True, line
    return False, 0


def can_connect(shop, from_labels, to: str, port: int) -> bool:
    """from_labels is None for a caller outside the cluster."""
    to_labels = shop.workloads[to].labels
    if from_labels is not None and not _direction(shop, from_labels, to_labels, "egress", port)[0]:
        return False
    return _direction(shop, to_labels, from_labels, "ingress", port)[0]


def trust_line(shop, account: str) -> int:
    """The line of the trust policy that lets this account take the role, or 0."""
    document = shop.aws["AssumeRolePolicyDocument"]
    subject = f"system:serviceaccount:{NAMESPACE}:{account}"
    for statement in document["Statement"]:
        if statement["Effect"] != "Allow" or statement["Action"] != "sts:AssumeRoleWithWebIdentity":
            raise ShopError("only allow statements for web identity are read")
        line, ok = 0, True
        for operator, pairs in statement["Condition"].items():
            if operator not in ("StringEquals", "StringLike"):
                raise ShopError(f"{operator} is not read by this program")
            for key, value in pairs.items():
                claim = key.rsplit(":", 1)[-1]
                actual = {"sub": subject, "aud": "sts.amazonaws.com"}[claim]
                hit = actual == value if operator == "StringEquals" else fnmatchcase(actual, value)
                ok = ok and hit
                if claim == "sub":
                    line = pairs.lines[key]
        if not line:
            raise ShopError("the trust policy must name the accounts it trusts")
        if ok:
            return line
    return 0


def _listed(value):
    return value if isinstance(value, list) else [value]


def role_allows(shop, action: str, resource: str) -> int:
    """The line of the role's policy that allows the action, or 0."""
    for policy in shop.aws["Policies"]:
        for statement in policy["PolicyDocument"]["Statement"]:
            _require_allow(statement)
            if any(fnmatchcase(action, a) for a in _listed(statement["Action"])) and any(
                    fnmatchcase(resource, r) for r in _listed(statement["Resource"])):
                return statement.lines["Action"]
    return 0


def _require_allow(statement: Map):
    if statement["Effect"] != "Allow" or set(statement) - {"Effect", "Action", "Resource"}:
        raise ShopError("only plain allow statements are read in the role's policy")


def check_need(shop: Shop, need) -> bool:
    check = need["check"]
    kind = check["kind"]
    if kind == "api":
        return allows(shop, check["account"], check["verb"], check["group"], check["resource"],
                      check.get("name", ""))
    workload = shop.workloads[check["workload"]]
    if kind == "from-internet":
        return can_connect(shop, None, workload.name, check["port"])
    if kind == "pod-api":
        return workload.token_mounted and allows(shop, workload.account, check["verb"], check["group"],
                                                 check["resource"], check.get("name", ""))
    if kind == "connect":
        return can_connect(shop, workload.labels, check["to"], check["port"])
    if kind == "holds-secret":
        return check["secret"] in workload.secrets
    if kind == "cloud":
        return (ROLE_NOTE in (shop.accounts[workload.account]["metadata"].get("annotations") or {})
                and trust_line(shop, workload.account) > 0
                and all(role_allows(shop, a, check["resource"]) for a in check["actions"]))
    raise ShopError(f"unknown check {kind}")


# ---- what an intruder reaches ---------------------------------------------

@dataclass
class Move:
    kind: str
    text: str
    file: str
    line: int
    needs: tuple = ()
    grants: tuple = ()
    order: int = 0


@dataclass
class Step:
    kind: str
    text: str
    file: str
    line: int
    quote: str
    source_title: str
    source: str
    grants: list = field(default_factory=list)


@dataclass
class Way:
    target: str
    steps: list


@dataclass
class Closed:
    door: str
    text: str
    file: str
    line: int
    quote: str


@dataclass
class Result:
    ways: list
    closed: list

    @property
    def way(self):
        return self.ways[0] if self.ways else None


def _account_line(shop, account):
    return shop.accounts[account]["metadata"].lines["name"]


def _role_note(shop, account) -> int:
    notes = shop.accounts[account]["metadata"].get("annotations") or {}
    return notes.lines[ROLE_NOTE] if ROLE_NOTE in notes else 0


def _maker(shop, account):
    for group, resource in WORKLOAD_KINDS:
        for role, rule in grants(shop, account, "create", group, resource):
            return resource, role, rule
    return None


def _moves(shop: Shop, facts: dict):
    """Every move the facts held now make possible: yields (new fact, move)."""
    pods = [f[1] for f in facts if f[0] == "pod"]
    accounts = [f[1] for f in facts if f[0] == "account"]
    for name in pods:
        w = shop.workloads[name]
        if w.token_mounted:
            yield ("account", w.account), Move(
                "token", f"The container holds the token of the account “{w.account}”. "
                "A token is the pass a program shows to Kubernetes.",
                "workloads.yaml", w.account_line, (("pod", name),), (("mounted", w.account),))
        for secret, line in w.secrets.items():
            yield ("secret", secret), Move(
                "own-secret", f"The secret “{secret}” is handed to this container, so they read it.",
                "workloads.yaml", line, (("pod", name),), (("env", name),))
        notes = shop.accounts[w.account]["metadata"].get("annotations") or {}
        if ROLE_NOTE in notes:
            yield ("cloud-token", w.account), Move(
                "cloud-token", f"The account “{w.account}” is marked for an AWS role, so the container "
                "also gets a token that AWS accepts.",
                "accounts.yaml", notes.lines[ROLE_NOTE], (("pod", name),), (("note", w.account),))

    for account in accounts:
        have = ("account", account)
        for secret, doc in shop.secrets.items():
            # "list" returns every value at once; "get" needs the name, which we assume is learnt.
            found = next(grants(shop, account, "list", "", "secrets"), None) or next(
                grants(shop, account, "get", "", "secrets", secret), None)
            if found:
                role, rule = found
                yield ("secret", secret), Move(
                    "read-secret", f"The account “{account}” may read secrets (stored passwords and "
                    "keys): {names}.",
                    "roles.yaml", rule.lines["verbs"], (have,), (("read", role, account),))
        maker = _maker(shop, account)
        if maker:
            resource, role, rule = maker
            yield ("new-pod",), Move(
                "new-pod", f"The account “{account}” may create {resource}. So they start a container "
                "of their own, under any account in the shop and with any label.",
                "roles.yaml", rule.lines["verbs"], (have,), (("create", role, account),))

    for fact in facts:
        if fact[0] != "secret":
            continue
        doc = shop.secrets[fact[1]]
        if doc["type"] == TOKEN_SECRET:
            owner = doc["metadata"]["annotations"]["kubernetes.io/service-account.name"]
            yield ("account", owner), Move(
                "secret-token", f"“{fact[1]}” is a long-lived token. With it they act as the account "
                f"“{owner}”.", "secrets.yaml", doc.lines["type"], (fact,))

    if ("new-pod",) in facts:
        made = facts[("new-pod",)]
        # Accounts marked for an AWS role first: AWS documents that route.
        for account in sorted(shop.accounts, key=lambda a: not _role_note(shop, a)):
            yield ("account", account), Move(
                "new-pod", made.text, made.file, made.line, (("new-pod",),), made.grants)
            note = _role_note(shop, account)
            yield ("cloud-token", account), Move(
                "cloud-token", f"Their own container runs as “{account}”"
                + (", an account marked for an AWS role, so it gets a token that AWS accepts." if note
                   else " and asks for a token that AWS accepts."),
                "accounts.yaml", note or _account_line(shop, account), (("new-pod",),))
        for secret in shop.secrets:
            yield ("secret", secret), Move(
                "new-pod", made.text, made.file, made.line, (("new-pod",),), made.grants)

    for fact in facts:
        if fact[0] != "cloud-token":
            continue
        line = trust_line(shop, fact[1])
        if line:
            yield ("role",), Move(
                "assume-role", f"AWS hands the role “{shop.aws['RoleName']}” to this token: the role's "
                f"trust rule accepts the account “{fact[1]}”.",
                "aws-role.json", line, (fact,), (("trust",),))

    if ("role",) in facts:
        line = role_allows(shop, "s3:GetObject", BACKUP_OBJECT)
        if line:
            yield ("data", "backups"), Move(
                "backups", "The role may read the database backups. The backups hold the customer "
                "database.", "aws-role.json", line, (("role",),))

    if ("secret", DB_LOGIN) in facts:
        yield from _database_moves(shop, facts, pods)


def _database_moves(shop, facts, pods):
    login = ("secret", DB_LOGIN)
    target = shop.workloads[DATABASE].labels
    for name in pods:
        labels = shop.workloads[name].labels
        if can_connect(shop, labels, DATABASE, DB_PORT):
            line = _direction(shop, target, labels, "ingress", DB_PORT)[1]
            yield ("data", "database"), Move(
                "database", "The network rule lets this container reach the database, and they have its "
                "password. They read the customer database.",
                "network.yaml", line, (("pod", name), login), (("net",),))
    if ("new-pod",) not in facts:
        return
    # A new container may carry whatever labels the rules ask for.
    choices = [{}] + [sel for p in shop.policies for rule in p["ingress"] for sel, _ in rule["peers"]]
    for labels in choices:
        if can_connect(shop, labels, DATABASE, DB_PORT):
            line = _direction(shop, target, labels, "ingress", DB_PORT)[1]
            label = ", ".join(f"{k}: {v}" for k, v in labels.items())
            yield ("data", "database"), Move(
                "database", f"They label the new container “{label}”, which the database's network rule "
                "lets in, and log in with the password. They read the customer database.",
                "network.yaml", line, (("new-pod",), login), (("net",),))
            return


def _reach(shop, start):
    facts = {("pod", start): Move(
        "start", f"Someone is running their own code inside the “{start}” container.",
        "workloads.yaml", shop.workloads[start].line)}
    order = 0
    while True:
        order += 1
        new = {}
        for fact, move in _moves(shop, facts):
            if fact not in facts and fact not in new:
                move.order = order
                new[fact] = move
        if not new:
            return facts
        facts.update(new)


def _way(shop, facts, target):
    seen, moves = set(), []

    def walk(fact):
        if fact not in seen:
            seen.add(fact)
            for needed in facts[fact].needs:
                walk(needed)
            moves.append((fact, facts[fact]))

    walk(("data", target))
    moves.sort(key=lambda pair: pair[1].order)
    steps, names = {}, {}
    for fact, move in moves:
        key = (move.kind, move.file, move.line)
        if key not in steps:
            title, url = SOURCES[move.kind]
            steps[key] = Step(move.kind, move.text, move.file, move.line,
                              shop.quote(move.file, move.line), title, url)
        steps[key].grants += [g for g in move.grants if g not in steps[key].grants]
        if move.kind == "read-secret":
            names.setdefault(key, []).append(f"“{fact[1]}”")
    for key, found in names.items():
        steps[key].text = steps[key].text.replace("{names}", " and ".join(found))
    # A secret or account taken from the new container belongs to the step that started it.
    return Way(target, list(steps.values()))


def _closed(shop, facts, start):
    w = shop.workloads[start]

    def door(name, text, file, line):
        return Closed(name, text, file, line, shop.quote(file, line))

    out = []
    if ("secret", DB_LOGIN) not in facts:
        rules = [r for _, role, _ in [b for b in shop.bindings if b[0] == w.account]
                 for r in shop.roles[role]["rules"] if "secrets" in r["resources"]]
        if rules:
            key = "resourceNames" if "resourceNames" in rules[0] else "verbs"
            out.append(door("The database password", "The account may read only the secrets named here, "
                            "and the database password is not one of them.", "roles.yaml",
                            rules[0].lines[key]))
        else:
            out.append(door("The database password", f"No rule lets the account “{w.account}” read any "
                            "secret, and none is handed to the container.", "accounts.yaml",
                            _account_line(shop, w.account)))
    db = next(p for p in shop.policies if p["ingress"] and p["selects"].get("app") == DATABASE)
    if not can_connect(shop, w.labels, DATABASE, DB_PORT):
        out.append(door("The way over the network", "The database accepts connections only from "
                        "containers with the label named here, and this one does not have it.", "network.yaml",
                        db["ingress"][0]["peers"][0][1]))
    notes = shop.accounts[w.account]["metadata"].get("annotations") or {}
    if ROLE_NOTE not in notes:
        out.append(door("The AWS role", "The account is not marked for any AWS role, so the container "
                        "gets no token that AWS accepts.", "accounts.yaml", _account_line(shop, w.account)))
    elif not trust_line(shop, w.account):
        sub = shop.aws["AssumeRolePolicyDocument"]["Statement"][0]["Condition"]["StringLike"]
        out.append(door("The AWS role", f"The role's trust rule does not accept the account "
                        f"“{w.account}”.", "aws-role.json", next(iter(sub.lines.values()))))
    return out


def analyse(shop: Shop, start: str) -> Result:
    facts = _reach(shop, start)
    ways = [_way(shop, facts, f[1]) for f in facts if f[0] == "data"]
    ways.sort(key=lambda w: (len(w.steps), w.target != "database"))
    return Result(ways, [] if ways else _closed(shop, facts, start))
