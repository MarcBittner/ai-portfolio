"""The request form. Every field has one strict shape, because its text can end up in a service file."""

import re
from dataclasses import dataclass


class FormError(ValueError):
    def __init__(self, field: str, message: str):
        super().__init__(message)
        self.field, self.message = field, message


@dataclass(frozen=True)
class Password:
    name: str
    secret: str | None
    value: str


@dataclass(frozen=True)
class Request:
    name: str
    image: str
    user: str
    ports: tuple[tuple[int, int], ...]
    program_folder: str
    log_file: str
    log_setting: str
    folders: tuple[str, ...]
    read_only: bool
    memory: str
    processes: str
    rights: tuple[str, ...]
    passwords: tuple[Password, ...]


_PATH = r"(/[A-Za-z0-9_-][A-Za-z0-9._-]*){1,8}"
_ENV = r"[A-Za-z_][A-Za-z0-9_]{0,39}"

# field: (label, longest, pattern of one value, may be empty, how many comma-separated values, what to type)
FIELDS = {
    "name": ("Service name", 31, r"[a-z][a-z0-9-]*", False, 1,
             "small letters, digits and hyphens, starting with a letter"),
    "image": ("Image", 200, r"[A-Za-z0-9][A-Za-z0-9._:/-]*(@sha256:[0-9a-f]{64})?", False, 1,
              "an image name such as registry.corp.example/base/web:1.0, with or without @sha256:..."),
    "user": ("User inside the container", 5, r"root|[0-9]{1,5}", False, 1, "root or a number up to 65535"),
    "ports": ("Ports", 60, r"[1-9][0-9]{0,4}:[1-9][0-9]{0,4}", True, 4, "server:container, such as 8080:80"),
    "program_folder": ("Program folder", 100, _PATH, False, 1, "a full path such as /opt/report"),
    "log_file": ("Log file", 100, _PATH, True, 1, "a full path such as /var/log/app/app.log, or nothing"),
    "log_setting": ("Setting that moves the log", 40, _ENV, True, 1, "a setting name such as REPORT_LOG"),
    "folders": ("Folders it may write to", 250, _PATH, True, 4, "full paths such as /var/lib/app"),
    "read_only": ("Read-only file system", 3, r"yes|no", False, 1, "yes or no"),
    "memory": ("Memory limit", 6, r"[1-9][0-9]{0,4}[mg]", True, 1, "a number with m or g, such as 512m"),
    "processes": ("Process limit", 6, r"[1-9][0-9]{0,5}", True, 1, "a number such as 200"),
    "rights": ("Extra rights asked for", 100, r"privileged|[A-Z][A-Z_]{2,29}", True, 4,
               "privileged, or names such as NET_ADMIN"),
    "passwords": ("Passwords and keys", 300, _ENV + r"=(secret:[a-z][a-z0-9-]{0,39}|[A-Za-z0-9_.!#+@-]{1,64})",
                  True, 4, "NAME=secret:secret-name, such as DB_PASSWORD=secret:db-password"),
}


def _values(field: str, text: str) -> list[str]:
    label, longest, pattern, empty, most, hint = FIELDS[field]
    if any(c != " " and not c.isprintable() for c in text):
        raise FormError(field, f"{label}: a line break or control character is not allowed, "
                               "because it could add a line to the service file.")
    if len(text) > longest:
        raise FormError(field, f"{label}: at most {longest} characters.")
    parts = [p.strip() for p in text.split(",")] if most > 1 else [text.strip()]
    if parts == [""]:
        if empty:
            return []
        raise FormError(field, f"{label}: please fill this in ({hint}).")
    if len(parts) > most or len(set(parts)) != len(parts) or not all(re.fullmatch(pattern, p) for p in parts):
        several = f" Up to {most}, separated by commas, each once." if most > 1 else ""
        raise FormError(field, f"{label}: please type {hint}.{several}")
    return parts


def read(data: dict) -> Request:
    if not isinstance(data, dict) or set(data) != set(FIELDS):
        raise FormError("form", "The form must have exactly its thirteen fields.")
    v = {}
    for field in FIELDS:
        if not isinstance(data[field], str):
            raise FormError(field, f"{FIELDS[field][0]}: text only.")
        v[field] = _values(field, data[field])

    def one(field: str) -> str:
        return v[field][0] if v[field] else ""

    ports = tuple((int(h), int(c)) for h, c in (p.split(":") for p in v["ports"]))
    if any(n > 65535 for pair in ports for n in pair) or len({h for h, _ in ports}) != len(ports):
        raise FormError("ports", "Ports: numbers up to 65535, and each server port once.")
    if one("user") != "root" and int(one("user")) > 65535:
        raise FormError("user", "User inside the container: please type root or a number up to 65535.")
    passwords = []
    for entry in v["passwords"]:
        name, value = entry.split("=", 1)
        secret = value.removeprefix("secret:") if value.startswith("secret:") else None
        passwords.append(Password(name, secret, value))
    if len({p.name for p in passwords}) != len(passwords):
        raise FormError("passwords", "Passwords and keys: give each name once.")
    return Request(
        name=one("name"), image=one("image"), user=one("user"), ports=ports,
        program_folder=one("program_folder"), log_file=one("log_file"), log_setting=one("log_setting"),
        folders=tuple(v["folders"]), read_only=one("read_only") == "yes", memory=one("memory"),
        processes=one("processes"), rights=tuple(v["rights"]), passwords=tuple(passwords),
    )
