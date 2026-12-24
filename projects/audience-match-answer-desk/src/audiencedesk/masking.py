"""Column masking by role, applied on the server so a masked value never reaches the page."""
from __future__ import annotations


def mask_email(v: str | None) -> str | None:
    if not v or "@" not in v:
        return v
    name, domain = v.split("@", 1)
    return f"{name[:1]}***@{domain}"


def mask_phone(v: str | None) -> str | None:
    return f"***-***-{v[-4:]}" if v else v


def mask_record(r: dict) -> dict:
    return {**r, "email": mask_email(r["email"]), "phone": mask_phone(r["phone"]),
            "email_sha256": r["email_sha256"][:8] + "..." if r["email_sha256"] else None}


def apply(role: str, customers: list[dict], asks: list[dict]) -> tuple[list[dict], list[dict]]:
    if role == "steward":
        return customers, asks
    customers = [{**c, "email": mask_email(c["email"]), "records": [mask_record(r) for r in c["records"]]}
                 for c in customers]
    return customers, [{**a, "a": mask_record(a["a"]), "b": mask_record(a["b"])} for a in asks]
