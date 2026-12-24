from promisedesk import judge, kube, settings, terraform

PROVIDERS = """
provider "aws" {
  region = "us-west-2"
}
provider "aws" {
  alias  = "recovery"
  region = "us-east-2"
}
provider "aws" {
  alias  = "third"
  region = "eu-west-1"
}
resource "aws_kms_key" "home" {}
resource "aws_kms_key" "recovery" {
  provider = aws.recovery
}
"""

BASE_SETTINGS = """
lost_region: us-west-2
recovery_region: us-east-2
people_on_shift: 1
promises:
  - {name: App, services: [app], back_within: 4h, lose_at_most: 15m, contract_usd_per_year: 100}
"""


def deployment(name="app", image="registry.example/app:1", env=None):
    lines = "".join(f"\n            - {{name: {k}, value: '{v}'}}" for k, v in (env or {}).items())
    block = f"\n          env:{lines}" if lines else ""
    return f"""
apiVersion: apps/v1
kind: Deployment
metadata: {{name: {name}, namespace: prod}}
spec:
  template:
    metadata:
      labels: {{app: {name}}}
    spec:
      containers:
        - name: app
          image: {image}{block}
"""


def facts(tf, env=None, extra_settings="", manifests=None):
    return judge.judge(
        terraform.read(PROVIDERS + tf),
        kube.read(manifests or deployment(env=env)),
        settings.read(BASE_SETTINGS + extra_settings),
    )


def database(tf, extra_settings="", backups=7, encrypted=True):
    source = f"""
resource "aws_db_instance" "main" {{
  identifier              = "main-db"
  multi_az                = true
  backup_retention_period = {backups}
  storage_encrypted       = {str(encrypted).lower()}
  tags = {{
    backup = "nightly"
  }}
}}
"""
    return facts(source + tf, {"DB_HOST": "main-db.data.internal"}, extra_settings).stores["main-db"]


def bucket(tf, extra_settings="copied_older_data: {docs: done}\n", encryption=None, versioned=True):
    source = """
resource "aws_s3_bucket" "docs" {
  bucket = "docs"
}
resource "aws_s3_bucket" "copy" {
  provider = aws.recovery
  bucket   = "docs-copy"
}
resource "aws_s3_bucket_versioning" "copy" {
  provider = aws.recovery
  bucket   = aws_s3_bucket.copy.id
  versioning_configuration {
    status = "Enabled"
  }
}
"""
    if versioned:
        source += """
resource "aws_s3_bucket_versioning" "docs" {
  bucket = aws_s3_bucket.docs.id
  versioning_configuration {
    status = "Enabled"
  }
}
"""
    if encryption:
        source += f"""
resource "aws_s3_bucket_server_side_encryption_configuration" "docs" {{
  bucket = aws_s3_bucket.docs.id
  rule {{
    apply_server_side_encryption_by_default {{
      sse_algorithm = "{encryption}"
    }}
  }}
}}
"""
    return facts(source + tf, {"DOCS_BUCKET": "docs"}, extra_settings).stores["docs"]


def copy_rule(inside="", destination="", target="aws_s3_bucket.copy.arn", status="Enabled"):
    return f"""
resource "aws_s3_bucket_replication_configuration" "docs" {{
  bucket = aws_s3_bucket.docs.id
  role   = "arn:aws:iam::111122223333:role/copy"
  rule {{
    status = "{status}"
    {inside}
    destination {{
      bucket = {target}
      {destination}
    }}
  }}
}}
"""


KMS_SELECTED = """
    source_selection_criteria {
      sse_kms_encrypted_objects {
        status = "Enabled"
      }
    }
"""


def kms_target(key):
    return f"""
      encryption_configuration {{
        replica_kms_key_id = {key}
      }}
"""
