"""The platform's rules. Each refusal carries one sentence and the line that mends it."""

import posixpath

from .form import FIELDS, Request
from .samples import CATALOG, REGISTRY

MEMORY_MOST_MB = 4096
PROCESSES_MOST = 4096
SYSTEM_FOLDERS = ("/bin", "/boot", "/dev", "/etc", "/lib", "/lib64", "/proc", "/root", "/sbin", "/sys", "/usr")

# What the page lists as the platform's rules, in the order they are checked.
RULES = {
    "registry": ("From our own registry", f"The image comes from {REGISTRY}."),
    "digest": ("Pinned by digest", "The image is named by its digest, a fingerprint of its exact content."),
    "user": ("No root inside", "The program does not run as root, the all-powerful user."),
    "rights": ("No extra rights", "No privileged mode and no added Linux capabilities."),
    "readonly": ("Read-only file system", "The program cannot change its own files."),
    "logfolder": ("Log in a named folder", "A log file lies in a folder that is named as writable."),
    "appfolder": ("Program and system stay locked", "No writable folder holds the program or the system."),
    "memory": ("Memory limit", f"A limit is set, at most {MEMORY_MOST_MB} MB."),
    "processes": ("Process limit", f"A limit is set, at most {PROCESSES_MOST}."),
    "port": ("No low port", "A service without root cannot open a server port below 1024."),
    "secret": ("No password in plain text", "Passwords and keys come from Podman secrets."),
}


def within(path: str, folder: str) -> bool:
    return path == folder or path.startswith(folder + "/")


def unsafe_folder(folder: str, program: str) -> bool:
    """True when writing there would let the program, or the system, be rewritten."""
    return within(program, folder) or any(within(folder, s) for s in SYSTEM_FOLDERS)


def as_form(req: Request) -> dict:
    return {
        "name": req.name, "image": req.image, "user": req.user,
        "ports": ",".join(f"{h}:{c}" for h, c in req.ports), "program_folder": req.program_folder,
        "log_file": req.log_file, "log_setting": req.log_setting, "folders": ",".join(req.folders),
        "read_only": "yes" if req.read_only else "no", "memory": req.memory, "processes": req.processes,
        "rights": ",".join(req.rights), "passwords": ",".join(f"{p.name}={p.value}" for p in req.passwords),
    }


def volume(req_name: str, folder: str) -> str:
    if folder == "/tmp":
        return "Tmpfs=/tmp"
    return f"Volume=%h/{req_name}/{folder.strip('/').replace('/', '-')}:{folder}:Z,U"


def _refusal(rule: str, why: str, lines=(), mend=None, no_mend=None, easy=None, easy_label=None) -> dict:
    return {"rule": rule, "title": RULES[rule][0], "why": why, "lines": list(lines), "mend": mend,
            "no_mend": no_mend, "easy": easy, "easy_label": easy_label}


def _registry_copy(image: str) -> str | None:
    copy = CATALOG.get(image.split("@")[0].rsplit("/", 1)[-1])
    if copy and _from_registry(image) and copy.split("@")[0] != image.split("@")[0]:
        return None  # our own image under another path is a different program
    return copy


def _from_registry(image: str) -> bool:
    return image.startswith(REGISTRY + "/")


def _image_rules(req: Request) -> list[dict]:
    out, form, copy = [], as_form(req), _registry_copy(req.image)
    mend = {**form, "image": copy} if copy else None
    lines = [f"Image={copy}"] if copy else []
    if not _from_registry(req.image):
        out.append(_refusal(
            "registry", f"The image does not come from {REGISTRY}, so nobody here controls what it holds.",
            lines, mend, None if copy else "Our registry has no copy of this image, so ask for one first."))
    if "@sha256:" not in req.image:
        out.append(_refusal(
            "digest", "A tag can be moved to other content tomorrow, while a digest always means these bytes.",
            lines, mend, None if copy else "Our registry lists no digest for this image, so ask for one."))
    return out


def _log_refusal(req: Request, rule: str, why: str) -> dict:
    """The one mend for a log: name its folder, or, if that folder is the program's, move the log."""
    form = as_form(req)
    safe = [f for f in req.folders if not unsafe_folder(f, req.program_folder)]
    folder = posixpath.dirname(req.log_file)
    easy = label = None
    unnamed = folder not in req.folders and len(req.folders) < FIELDS["folders"][4]
    if unsafe_folder(folder, req.program_folder) and folder != "/" and unnamed:
        easy, label = {**form, "folders": ",".join([*req.folders, folder])}, f"Try: let it write to {folder}"
    if req.log_file and (unsafe_folder(folder, req.program_folder) or folder == "/"):
        if not req.log_setting:
            return _refusal(rule, why, no_mend="The program has no setting for where its log goes, so ask "
                            "the makers of the program for one.", easy=easy, easy_label=label)
        folder = f"/var/log/{req.name}"
        if unsafe_folder(folder, req.program_folder):
            return _refusal(rule, why, no_mend="The usual log folder holds the program, so choose another "
                            "program folder or name.", easy=easy, easy_label=label)
        log = f"{folder}/{posixpath.basename(req.log_file)}"
        lines = [f"Environment={req.log_setting}={log}", volume(req.name, folder)]
        form = {**form, "log_file": log}
    else:
        lines = [volume(req.name, folder)] if req.log_file else []
    if req.log_file and not any(within(folder, f) for f in safe):
        safe.append(folder)
    lines += [f"# remove the writable folder {f}" for f in req.folders if f not in safe]
    if len(safe) > FIELDS["folders"][4]:
        return _refusal(rule, why, no_mend="The form takes four writable folders, so remove one first.")
    return _refusal(rule, why, lines, {**form, "folders": ",".join(safe)}, easy=easy, easy_label=label)


def check(req: Request) -> list[dict]:
    form = as_form(req)
    out = _image_rules(req)
    if req.user in ("root", "0") or (req.user.isdigit() and int(req.user) == 0):
        out.append(_refusal("user", "A program that runs as root and is broken into holds every right inside "
                            "the container.", ["User=10001"], {**form, "user": "10001"}))
    if req.rights:
        out.append(_refusal("rights", f"It asks for {', '.join(req.rights)}, which opens parts of the server "
                            "that an ordinary program never needs.", ["DropCapability=all"], {**form, "rights": ""}))
    if not req.read_only:
        out.append(_refusal("readonly", "With a writable file system, anyone who gets in can change the "
                            "program itself.", ["ReadOnly=true"], {**form, "read_only": "yes"}))
    if req.log_file and not any(within(req.log_file, f) and f != req.log_file for f in req.folders):
        out.append(_log_refusal(req, "logfolder", f"On a read-only file system the program cannot write its "
                                f"log to {req.log_file}, and it would stop."))
    bad = [f for f in req.folders if unsafe_folder(f, req.program_folder)]
    if bad:
        why = (f"Writing to {bad[0]} would let the program or the system be rewritten, and a folder from the "
               "server laid over it would hide what the image put there.")
        if req.log_file and any(within(req.log_file, f) for f in bad):
            out.append(_log_refusal(req, "appfolder", why))
        else:
            keep = ",".join(f for f in req.folders if f not in bad)
            out.append(_refusal("appfolder", why, [f"# remove the writable folder {f}" for f in bad],
                                {**form, "folders": keep}))
    size = int(req.memory[:-1]) * (1024 if req.memory.endswith("g") else 1) if req.memory else 0
    if not 0 < size <= MEMORY_MOST_MB:
        why = (f"{req.memory} is more than the {MEMORY_MOST_MB} MB a service may have." if req.memory
               else "Without a limit one leaking program can take the memory of the whole server.")
        out.append(_refusal("memory", why, ["PodmanArgs=--memory=512m"], {**form, "memory": "512m"}))
    if not 0 < int(req.processes or 0) <= PROCESSES_MOST:
        why = (f"{req.processes} is more than the {PROCESSES_MOST} processes a service may start."
               if req.processes else "Without a limit a program that keeps starting copies can stall the server.")
        out.append(_refusal("processes", why, ["PidsLimit=200"], {**form, "processes": "200"}))
    low = [h for h, _ in req.ports if h < 1024]
    if low:
        taken = {h for h, _ in req.ports if h >= 1024}
        moved = []
        for host, inside in req.ports:
            if host < 1024:
                host += 8000
                while host in taken:
                    host += 1
                taken.add(host)
            moved.append((host, inside))
        changed = [f"PublishPort={h}:{c}" for (h, c), (old, _) in zip(moved, req.ports) if h != old]
        out.append(_refusal("port", f"The service runs without root, and Linux does not let it open server "
                            f"port {low[0]}.", changed, {**form, "ports": ",".join(f"{h}:{c}" for h, c in moved)}))
    plain = [p for p in req.passwords if p.secret is None]
    if plain:
        secrets = {p.name: p.secret or p.name.lower().replace("_", "-").strip("-") or "app-secret"
                   for p in req.passwords}
        if any(not s[0].isalpha() for s in secrets.values()):
            secrets = {n: s if s[0].isalpha() else "s-" + s for n, s in secrets.items()}
        out.append(_refusal(
            "secret", f"{plain[0].name} is typed as plain text, so anyone who reads the file has it: store a "
            "new value as a Podman secret and treat the old one as leaked.",
            [f"Secret={secrets[p.name][:40]},type=env,target={p.name}" for p in plain],
            {**form, "passwords": ",".join(f"{n}=secret:{s[:40]}" for n, s in secrets.items())}))
    return out
