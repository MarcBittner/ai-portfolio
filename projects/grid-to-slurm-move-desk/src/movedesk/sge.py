"""Grid Engine job script to Slurm. Text in, text out: nothing in a script is ever run."""

import math
import re

MAX_DIRECTIVES = 80
NO_ARG = {"-cwd", "-V"}
TWO_ARGS = {"-pe"}


class ScriptError(ValueError):
    pass


def _gigabytes(text):
    m = re.fullmatch(r"(\d{1,7}(?:\.\d{1,3})?)([kKmMgGtT]?)", text)
    if not m:
        raise ScriptError(f"memory value {text!r} is not a number with K, M, G or T")
    unit = {"": 1 / 1024**3, "k": 1 / 1024**2, "m": 1 / 1024, "g": 1, "t": 1024}[m[2].lower()]
    return float(m[1]) * unit


def slurm_mem(gb):
    return f"{int(gb)}G" if gb == int(gb) else f"{math.ceil(gb * 1024)}M"


def _seconds(text):
    if not re.fullmatch(r"\d{1,7}|\d{0,4}:\d{0,2}:\d{0,2}", text):
        raise ScriptError(f"run time {text!r} is not seconds or hours:minutes:seconds")
    total = 0
    for part in text.split(":"):
        total = total * 60 + int(part or 0)
    return total


def slurm_time(seconds):
    days, rest = divmod(int(seconds), 86400)
    clock = f"{rest // 3600:02d}:{rest % 3600 // 60:02d}:{rest % 60:02d}"
    return f"{days}-{clock}" if days else clock


def _count(text, what):
    if not re.fullmatch(r"\d{1,6}", text) or not int(text):
        raise ScriptError(f"{what} {text!r} is not a whole number above zero")
    return int(text)


def _path(text, array):
    job = "%A" if array else "%j"
    for old, new in (("JOB_NAME", "%x"), ("JOB_ID", job), ("TASK_ID", "%a"), ("HOSTNAME", "%N")):
        text = text.replace("${" + old + "}", new).replace("$" + old, new)
    return text


def _split(line):
    words = line[2:].split(" #")[0].split()
    i = 0
    while i < len(words):
        flag = words[i]
        take = 0 if flag in NO_ARG else 2 if flag in TWO_ARGS else 1
        yield flag, words[i + 1 : i + 1 + take]
        i += 1 + take


def parse(script):
    lines = script.replace("\r\n", "\n").split("\n")
    found = [pair for line in lines if line.startswith("#$") for pair in _split(line)]
    if len(found) > MAX_DIRECTIVES:
        raise ScriptError(f"more than {MAX_DIRECTIVES} #$ options")
    body = [line for line in lines if not line.startswith("#$") and not line.startswith("#!")]
    while body and not body[0].strip():
        body.pop(0)
    while body and not body[-1].strip():
        body.pop()
    shebang = lines[0] if lines[0].startswith("#!") else "#!/bin/bash"
    return shebang, found, body


def request(found):
    """What the script asks for, in one shape."""
    req = {"name": "job", "cpus": 1, "tasks": 1, "mpi": False, "mem_gb": None, "per_slot": False,
           "seconds": None, "gpus": 0, "array": None, "limit": None, "join": False}
    for flag, args in found:
        if flag in NO_ARG:
            continue
        if len(args) < (2 if flag in TWO_ARGS else 1):
            raise ScriptError(f"{flag} has no value")
        value = args[-1]
        if flag == "-N":
            req["name"] = value
        elif flag == "-pe":
            slots = _count(value.split("-")[-1], "slot count")
            req["mpi"] = bool(re.search(r"mpi|orte", args[0], re.IGNORECASE))
            req["tasks" if req["mpi"] else "cpus"] = slots
        elif flag == "-l":
            for item in value.split(","):
                key, _, val = item.partition("=")
                if key in ("h_vmem", "mem_free", "virtual_free") and (key == "h_vmem" or req["mem_gb"] is None):
                    req["mem_gb"] = _gigabytes(val)
                elif key == "h_rt":
                    req["seconds"] = _seconds(val)
                elif key in ("gpu", "gpu_card", "gpus"):
                    req["gpus"] = _count(val, "GPU count")
        elif flag == "-t":
            if not re.fullmatch(r"\d{1,7}(-\d{1,7}(:\d{1,7})?)?", value):
                raise ScriptError(f"-t {value!r} is not first-last or first-last:step")
            req["array"] = value
        elif flag == "-tc":
            req["limit"] = _count(value, "-tc")
        elif flag == "-j":
            req["join"] = value.lower().startswith("y")
    req["per_slot"] = any(flag == "-pe" for flag, _ in found)
    return req


def _variables(line, req):
    job = "SLURM_ARRAY_JOB_ID" if req["array"] else "SLURM_JOB_ID"
    names = {"SGE_TASK_ID": "SLURM_ARRAY_TASK_ID", "NSLOTS": "SLURM_NTASKS" if req["mpi"] else "SLURM_CPUS_PER_TASK",
             "SGE_O_WORKDIR": "SLURM_SUBMIT_DIR", "JOB_ID": job, "JOB_NAME": "SLURM_JOB_NAME"}
    return re.sub(r"\$(\{?)(" + "|".join(names) + r")\b", lambda m: "$" + m[1] + names[m[2]], line)


def translate(script, sizes=None):
    """sizes, when given, replaces memory, cores and time with measured values."""
    shebang, found, body = parse(script)
    req = request(found)
    if sizes:
        req.update({k: sizes[k] for k in ("cpus", "mem_gb", "seconds", "per_slot")})
    out, rows = [], []

    def add(source, directives, note="", status="moved"):
        out.extend(f"#SBATCH {d}" for d in directives)
        rows.append({"from": source, "to": " ".join(directives), "note": note, "status": status})

    def memory():
        if req["mem_gb"] is None:
            return []
        key = "--mem-per-cpu" if req["per_slot"] else "--mem"
        return [f"{key}={slurm_mem(req['mem_gb'])}"]

    seen = set()
    for flag, args in found:
        value = args[-1] if args else ""
        source = " ".join([flag, *args])
        if flag == "-N":
            add(source, [f"--job-name={value}"])
        elif flag == "-pe":
            if req["mpi"]:
                add(source, [f"--ntasks={req['tasks']}"], "One MPI rank per slot.")
            else:
                add(source, ["--nodes=1", "--ntasks=1", f"--cpus-per-task={req['cpus']}"], "Cores of one process.")
        elif flag == "-l":
            for item in value.split(","):
                key, _, val = item.partition("=")
                if key in ("h_vmem", "mem_free", "virtual_free"):
                    if "mem" not in seen:
                        seen.add("mem")
                        note = ("Grid Engine counts this per slot, so it must stay per CPU. "
                                "As --mem it would give the job a fraction.") if req["per_slot"] else \
                            "One slot, so per job."
                        add(f"-l {item}", memory(), note)
                    else:
                        rows.append({"from": f"-l {item}", "to": "", "status": "moved",
                                     "note": "Covered by the memory line above."})
                elif key == "h_rt":
                    add(f"-l {item}", [f"--time={slurm_time(req['seconds'])}"])
                elif key in ("gpu", "gpu_card", "gpus"):
                    add(f"-l {item}", [f"--gres=gpu:{req['gpus']}"],
                        "Per node in Slurm. Check how your site counted it: per slot or per job.")
                elif key == "exclusive" and val.lower() in ("true", "1"):
                    add(f"-l {item}", ["--exclusive"])
                else:
                    add(f"-l {item}", [], "A site-defined resource: map it to a feature or gres of your cluster.",
                        "by hand")
        elif flag == "-t":
            limit = f"%{req['limit']}" if req["limit"] else ""
            add(source, [f"--array={value}{limit}"])
        elif flag == "-tc":
            if req["array"]:
                rows.append({"from": source, "to": f"%{req['limit']} on --array", "note": "", "status": "moved"})
            else:
                add(source, [], "Limits an array, and this script has none.", "by hand")
        elif flag == "-q":
            add(source, [f"--partition={value.split('.')[0]}"], "Check the partition name on your cluster.", "check")
        elif flag in ("-o", "-e"):
            add(source, [f"--{'output' if flag == '-o' else 'error'}={_path(value, req['array'])}"],
                "Slurm does not create the folder: make it before you submit." if "/" in value else "")
        elif flag == "-j":
            rows.append({"from": source, "to": "", "status": "moved",
                         "note": "Slurm joins both streams unless --error is given."})
        elif flag == "-M":
            add(source, [f"--mail-user={value}"])
        elif flag == "-m":
            kinds = [k for letter, k in (("b", "BEGIN"), ("e", "END"), ("a", "FAIL")) if letter in value]
            add(source, [f"--mail-type={','.join(kinds) or 'NONE'}"])
        elif flag == "-cwd":
            rows.append({"from": source, "to": "", "note": "Slurm starts in the submit folder already.",
                         "status": "moved"})
        elif flag == "-V":
            add(source, ["--export=ALL"], "Copies your shell into the job, which makes runs hard to repeat.", "check")
        elif flag == "-S":
            shebang = f"#!{value}"
            rows.append({"from": source, "to": shebang, "note": "", "status": "moved"})
        elif flag in ("-P", "-A"):
            add(source, [f"--account={value}"], "Check the account name in sacctmgr.", "check")
        elif flag == "-r":
            add(source, ["--requeue" if value.lower().startswith("y") else "--no-requeue"])
        elif flag == "-hold_jid":
            add(source, [], f"Slurm waits on job ids: sbatch --dependency=afterok:<id of {value}>.", "by hand")
        else:
            add(source, [], "No safe one-line match in Slurm.", "by hand")
    if req["mem_gb"] is not None and "mem" not in seen and sizes:
        add("(measured)", memory(), "Added from past runs.")
    if req["seconds"] is not None and sizes and not any("--time=" in d for d in out):
        add("(measured)", [f"--time={slurm_time(req['seconds'])}"], "Added from past runs.")
    if sizes and req["cpus"] > 1 and not req["mpi"] and not any("--cpus-per-task" in d for d in out):
        add("(measured)", [f"--cpus-per-task={req['cpus']}"], "Added from past runs.")

    left = [f"# NOT TRANSLATED: {r['from']}" for r in rows if r["status"] == "by hand"]
    lines = [_variables(line, req) for line in body]
    for word, note in (("PE_HOSTFILE", "Slurm has no host file; srun or an MPI built for Slurm needs none."),
                       ("TMPDIR", "Slurm sets no per-job $TMPDIR unless your site adds one.")):
        if any(word in line for line in lines):
            rows.append({"from": f"${word}", "to": "", "note": note, "status": "check"})
    text = "\n".join([shebang, *out, *left, "", *lines]) + "\n"
    return {"script": text, "rows": rows, "request": req}
