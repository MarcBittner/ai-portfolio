"""The invented main branch and the example merge requests made from it."""

import re
from pathlib import Path

from .gate import FILE_NAMES

HERE = Path(__file__).parent
MAIN = {key: (HERE / "sample" / name).read_text() for key, name in FILE_NAMES.items()}


def _block(text: str, start: str) -> str:
    at = text.index(start)
    return text[at : text.index("\n}\n", at) + 3]


def _resize() -> dict:
    return {**MAIN, "terraform": MAIN["terraform"].replace('"db.r7g.2xlarge"', '"db.r7g.4xlarge"')}


def _drop_replica() -> dict:
    tf = MAIN["terraform"]
    return {**MAIN, "terraform": tf.replace(_block(tf, 'resource "aws_db_instance" "chart_recovery"'), "")}


def _copy_rule() -> dict:
    tf = MAIN["terraform"]
    rule = _block(tf, 'resource "aws_s3_bucket_replication_configuration" "documents"')
    less = re.sub(r"\n *source_selection_criteria \{\n *sse_kms_encrypted_objects \{[^{}]*\}\n *\}", "", rule)
    less = re.sub(r"\n *encryption_configuration \{[^{}]*\}", "", less)
    tf = tf.replace(rule, less).replace(_block(tf, 'resource "aws_iam_role_policy" "documents_copy_keys"'), "")
    return {**MAIN, "terraform": tf}


def _new_secret() -> dict:
    tf = MAIN["terraform"] + """
resource "aws_secretsmanager_secret" "second_state" {
  name = "prod/second-state-registry"
}
"""
    mf = MAIN["manifests"].replace(
        "            - secretRef: {name: registry-keys}\n",
        "            - secretRef: {name: registry-keys}\n            - secretRef: {name: second-state-registry}\n",
    )
    mf += """---
apiVersion: external-secrets.io/v1
kind: ExternalSecret
metadata:
  name: second-state-registry
  namespace: prod
spec:
  secretStoreRef: {kind: ClusterSecretStore, name: aws}
  target: {name: second-state-registry}
  dataFrom:
    - extract: {key: prod/second-state-registry}
"""
    recovery = MAIN["recovery"].replace(
        "secrets:\n", "secrets:\n  prod/second-state-registry: {reissue: 3d, issued_by: the second state registry}\n"
    )
    return {"terraform": tf, "manifests": mf, "recovery": recovery}


def merge_requests() -> list[dict]:
    given = [
        ("resize", "!41 Bigger chart database for flu season", _resize),
        ("replica", "!42 Save money: remove the chart database standby", _drop_replica),
        ("copy-rule", "!43 Tidy the copy rule for scanned charts", _copy_rule),
        ("secret", "!44 Report vaccines to a second state", _new_secret),
    ]
    return [{"id": i, "title": t, "files": make()} for i, t, make in given]
