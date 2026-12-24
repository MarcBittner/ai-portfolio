ROLES = {
    "review_attorney": {
        "label": "Agent for the review attorney",
        "matters": ["HV-102"],
        "privilege": ["none", "attorney-client", "work-product"],
        "confidentiality": ["standard", "confidential", "restricted"],
        "doc_types": ["email", "memo", "test-report", "contract", "policy", "ticket"],
    },
    "contract_reviewer": {
        "label": "Agent for a contract reviewer",
        "matters": ["HV-102"],
        "privilege": ["none"],
        "confidentiality": ["standard", "confidential"],
        "doc_types": ["email", "memo", "test-report", "contract", "policy", "ticket"],
    },
    "outside_expert": {
        "label": "Agent for the outside engineering expert",
        "matters": ["HV-102"],
        "privilege": ["none"],
        "confidentiality": ["standard"],
        "doc_types": ["email", "test-report", "ticket"],
    },
}


def where(role: str) -> tuple[str, list[str]]:
    r = ROLES[role]
    clauses, params = [], []
    for column, key in (
        ("matter_id", "matters"),
        ("privilege", "privilege"),
        ("confidentiality", "confidentiality"),
        ("doc_type", "doc_types"),
    ):
        clauses.append(f"d.{column} IN ({','.join('?' * len(r[key]))})")
        params += r[key]
    return " AND ".join(clauses), params


def may_see(role: str, doc) -> bool:
    r = ROLES[role]
    return (
        doc["matter_id"] in r["matters"]
        and doc["privilege"] in r["privilege"]
        and doc["confidentiality"] in r["confidentiality"]
        and doc["doc_type"] in r["doc_types"]
    )
