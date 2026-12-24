"""An invented incident at an invented parcel company. Account numbers, keys and addresses are made up."""
from pathlib import Path

HERE = Path(__file__).parent / "sample"

# What a runbook in alphabetical comfort does first: secrets, then the key, then the host.
DRAFT = ["rotate:prod/orders-db", "rotate:prod/github-bot", "rotate:prod/azure-backup", "rotate:prod/gcp-routes",
         "keysoff:ci-deploy", "isolate:web-03"]


def documents() -> dict[str, str]:
    return {name: (HERE / f"{name}.json").read_text() for name in ("iam", "trail", "estate")}
