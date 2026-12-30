"""Rules for the two things that most often break a Django and Celery release: old code meeting a new schema, and queued tasks meeting new code."""
import ast
from datetime import date, datetime, timedelta

# A made-up trading calendar for a booking site: days when a fault costs the most.
PEAKS = [
    ("spring bank holiday weekend", date(2027, 5, 28), date(2027, 5, 31)),
    ("school summer holidays", date(2027, 7, 23), date(2027, 8, 31)),
    ("January booking rush", date(2027, 1, 1), date(2027, 1, 10)),
]


class BadInput(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


def _parse(text, field):
    try:
        return ast.parse(text)
    except SyntaxError as e:
        raise BadInput(field, f"This is not valid Python: line {e.lineno}, {e.msg}.") from None
    except (ValueError, RecursionError, MemoryError):
        raise BadInput(field, "This text is too deeply nested or has characters Python cannot read.") from None


def _name(node):
    return node.attr if isinstance(node, ast.Attribute) else node.id if isinstance(node, ast.Name) else ""


def _kw(call, name):
    return next((k.value for k in call.keywords if k.arg == name), None)


def _true(node):
    return isinstance(node, ast.Constant) and node.value is True


def _finding(rule, line, title, why, fix):
    return {"rule": rule, "line": line, "title": title, "why": why, "fix": fix}


def check_migration(text):
    tree = _parse(text, "migration")
    calls = sorted((n for n in ast.walk(tree) if isinstance(n, ast.Call)), key=lambda n: n.lineno)
    non_atomic = any(
        isinstance(n, ast.Assign) and any(_name(t) == "atomic" for t in n.targets) and isinstance(n.value, ast.Constant) and n.value.value is False
        for n in ast.walk(tree)
    )
    new_models = {v.value for c in calls if _name(c.func) == "CreateModel" and isinstance(v := _kw(c, "name"), ast.Constant) and isinstance(v.value, str)}
    found = []
    for c in calls:
        op, line = _name(c.func), c.lineno
        model = _kw(c, "model_name")
        if isinstance(model, ast.Constant) and str(model.value).lower() in {m.lower() for m in new_models}:
            continue
        if op in ("RemoveField", "DeleteModel"):
            found.append(_finding("remove-field", line, f"{op} while the old code is still running",
                                  "Servers on the old version still read it during the rollout, and you cannot roll back once it is gone.",
                                  "Release the code that stops using it first. Drop it in a later release."))
        elif op in ("RenameField", "RenameModel"):
            found.append(_finding("rename", line, f"{op} breaks whichever version does not know the new name",
                                  "Old and new servers run side by side during a rollout.",
                                  "Add the new name, write to both, move reads over, then remove the old one."))
        elif op == "AddField":
            field = _kw(c, "field")
            if isinstance(field, ast.Call) and _name(field.func) != "ManyToManyField" and not _true(_kw(field, "null")) and _kw(field, "db_default") is None:
                found.append(_finding("add-required-column", line, "New required column: inserts from the old code will fail",
                                      "Django applies default= in Python, so old code inserts a row without this column.",
                                      "Use null=True, or db_default= (Django 5), and tighten it in a later release."))
        elif op == "AlterField":
            found.append(_finding("alter-field", line, "AlterField may rewrite or scan the table",
                                  "Changing a type or adding a constraint can lock a large table while it runs.",
                                  "Read the SQL with sqlmigrate. If it rewrites, add a new column and backfill in batches."))
        elif op in ("AddIndex", "AddConstraint"):
            found.append(_finding("locking-index", line, f"{op} can block writes while it builds",
                                  "On a large bookings table, new bookings wait until it finishes.",
                                  "Use AddIndexConcurrently with atomic = False, or add the constraint as NOT VALID and validate it later."))
        elif op in ("AddIndexConcurrently", "RemoveIndexConcurrently") and not non_atomic:
            found.append(_finding("concurrent-in-transaction", line, f"{op} fails inside a transaction",
                                  "PostgreSQL refuses a concurrent index build in a transaction, so the deploy stops here.",
                                  "Add atomic = False to the Migration class."))
        elif op == "RunPython" and len(c.args) < 2 and _kw(c, "reverse_code") is None:
            found.append(_finding("no-reverse", line, "RunPython with no way back", "A rollback stops at this migration.",
                                  "Pass reverse_code, for example migrations.RunPython.noop when that is safe."))
        elif op == "RunSQL" and len(c.args) < 2 and _kw(c, "reverse_sql") is None:
            found.append(_finding("no-reverse", line, "RunSQL with no way back", "A rollback stops at this migration.", "Pass reverse_sql."))
    return found


def _tasks(text, field):
    out = {}
    for n in ast.walk(_parse(text, field)):
        if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef):
            decs = [d.func if isinstance(d, ast.Call) else d for d in n.decorator_list]
            if any(_name(d).endswith("task") for d in decs):
                a = n.args
                positional = [x.arg for x in a.posonlyargs + a.args]
                bound = any(isinstance(d, ast.Call) and _true(_kw(d, "bind")) for d in n.decorator_list)
                required = positional[: len(positional) - len(a.defaults)]
                out[n.name] = {
                    "positional": positional[bound:],
                    "required": set(required[bound:]) | {x.arg for x, d in zip(a.kwonlyargs, a.kw_defaults, strict=True) if d is None},
                    "keywords": set(positional[bound:]) | {x.arg for x in a.kwonlyargs},
                    "star": a.vararg is not None,
                    "kwargs": a.kwarg is not None,
                    "line": n.lineno,
                }
    return out


def check_tasks(before, after):
    old, new = _tasks(before, "tasks_before"), _tasks(after, "tasks_after")
    found = []
    for name, o in old.items():
        n = new.get(name)
        if n is None:
            found.append(_finding("task-gone", o["line"], f"Task {name} is gone or renamed",
                                  "Messages already in the queue still ask for it, and the new workers reject them.",
                                  "Keep the old task for one release, forwarding to the new one."))
            continue
        problems = []
        added = sorted(n["required"] - o["required"])
        if added:
            problems.append(f"now requires {', '.join(added)}")
        if not n["star"] and n["positional"][: len(o["positional"])] != o["positional"]:
            problems.append("takes its arguments in a different order or number")
        lost = sorted(o["keywords"] - n["keywords"])
        if lost and not n["kwargs"]:
            problems.append(f"no longer accepts {', '.join(lost)}")
        if problems:
            found.append(_finding("task-signature", n["line"], f"Queued {name} messages can fail: it {'; '.join(problems)}",
                                  "Messages sent by the old code are run by the new workers.",
                                  "Give new arguments a default and add them at the end. Remove old ones a release later."))
    return found


def _peak(day):
    return next((label for label, a, b in PEAKS if a <= day <= b), None)


def _problems(t):
    out = []
    if label := _peak(t.date()):
        if not (t.weekday() in (1, 2) and 7 <= t.hour < 9):
            out.append(f"It is inside the {label}. In a peak, release only Tuesday or Wednesday, 07:00 to 09:00.")
        return out
    if t.weekday() >= 4:
        out.append("Friday to Sunday: fewer people are at work when a fault shows.")
    if not 7 <= t.hour < 15:
        out.append("Outside 07:00 to 15:00: a fault would run into the evening booking hours or the night.")
    if _peak(t.date() + timedelta(days=1)):
        out.append("A peak starts tomorrow.")
    return out


def release_time(when):
    problems = _problems(when)
    if not problems:
        return {"ok": True, "problems": [], "suggested": None}
    t = when.replace(minute=0, second=0, microsecond=0)
    for _ in range(24 * 90):
        t += timedelta(hours=1)
        wanted = 7 if _peak(t.date()) else 10
        if t.hour == wanted and t.weekday() in (1, 2, 3) and not _problems(t):
            break
    return {"ok": False, "problems": problems, "suggested": datetime.strftime(t, "%Y-%m-%dT%H:%M")}
