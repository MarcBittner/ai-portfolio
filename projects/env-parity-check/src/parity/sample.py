"""Made-up inputs for an invented service."""

_BASE = """# terragrunt.hcl for {env} (made-up service)
inputs = {{
  environment           = "{env}"
  image_tag             = "{tag}"
  node_version          = "{node}"
  engine_version        = "{engine}"
  health_check_path     = "/health"
  desired_count         = {count}
  memory                = {memory}
  instance_class        = "{klass}"
  multi_az              = {az}
  deletion_protection   = {protect}
  backup_retention_days = {backup}
  database_password     = "{password}"
  env_vars = {{
    LOG_LEVEL = "{log}"
{extra_vars}  }}
  feature_flags = {{
{flags}  }}
}}
"""


def _secret(env: str) -> str:
    return f"arn:aws:secretsmanager:us-east-1:111122223333:secret:{env}/db"


def sample() -> dict[str, str]:
    queue = '    PUSH_QUEUE = "{}-push"\n'
    return {
        "dev": _BASE.format(env="dev", tag="v2.15.0-rc2", node="20", engine="8.0.mysql_aurora.3.05.2", count=1, memory=512, klass="db.t4g.medium", az="false", protect="false", backup=1,
                            password=_secret("dev"), log="debug", extra_vars=queue.format("dev"), flags="    photo_replies = true\n    weekly_digest = true\n"),
        "prestaging": _BASE.format(env="pre-staging", tag="v2.14.0", node="20", engine="8.0.mysql_aurora.3.05.2", count=2, memory=1024, klass="db.r6g.large", az="true", protect="true", backup=7,
                                   password=_secret("prestaging"), log="info", extra_vars=queue.format("prestaging"), flags="    photo_replies = true\n    weekly_digest = false\n"),
        "prod": _BASE.format(env="prod", tag="v2.13.3", node="18", engine="8.0.mysql_aurora.3.05.2", count=4, memory=2048, klass="db.r6g.large", az="true", protect="true", backup=3,
                             password="example-not-a-real-password", log="info", extra_vars="", flags="    weekly_digest = false\n"),
    }
