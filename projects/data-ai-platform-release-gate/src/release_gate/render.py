from .spec import Spec


def files(s: Spec) -> dict[str, str]:
    name = s.product.replace("-", "_")
    kms = (
        '  encryption_type = "KMS"\n  kms_key_id      = aws_kms_key.stream.arn\n'
        if s.stream_kms
        else ""
    )
    key = (
        'resource "aws_kms_key" "stream" {\n  enable_key_rotation = true\n}\n\n'
        if s.stream_kms
        else ""
    )
    actions, resource = (
        ('["kinesis:GetRecords", "kinesis:GetShardIterator", "kinesis:DescribeStream"]',
         "aws_kinesis_stream.readings.arn")
        if s.consumer_iam == "scoped"
        else ('["kinesis:*"]', '"*"')
    )
    endpoint = (
        '\nresource "aws_vpc_endpoint" "kinesis" {\n  vpc_id            = var.vpc_id\n'
        '  service_name      = "com.amazonaws.${var.region}.kinesis-streams"\n'
        '  vpc_endpoint_type = "Interface"\n  subnet_ids        = var.private_subnet_ids\n}\n'
        if s.private_endpoints
        else ""
    )
    guardrail = (
        '\nresource "aws_bedrock_guardrail" "assistant" {\n'
        f'  name                      = "{s.product}-assistant"\n'
        '  blocked_input_messaging   = "This assistant cannot help with that."\n'
        '  blocked_outputs_messaging = "This assistant cannot share that."\n'
        "  sensitive_information_policy_config {\n    pii_entities_config {\n"
        '      type   = "NAME"\n      action = "BLOCK"\n    }\n  }\n}\n'
        if s.guardrail
        else ""
    )
    main_tf = (
        f'{key}resource "aws_kinesis_stream" "readings" {{\n  name        = "{s.product}"\n'
        f"  shard_count = 4\n{kms}}}\n\n"
        f'resource "aws_iam_role_policy" "consumer" {{\n  name   = "{s.product}-consumer"\n'
        "  role   = var.consumer_role\n  policy = jsonencode({\n"
        '    Version = "2012-10-17"\n    Statement = [{\n      Effect   = "Allow"\n'
        f"      Action   = {actions}\n      Resource = {resource}\n    }}]\n  }})\n}}\n"
        f"{endpoint}{guardrail}"
    )
    policy = (
        "      job_clusters:\n        - job_cluster_key: ingest\n"
        "          new_cluster:\n            policy_id: ${var.job_cluster_policy_id}\n"
        if s.cluster_policy
        else "      job_clusters:\n        - job_cluster_key: ingest\n          new_cluster:\n"
        "            num_workers: 20\n"
    )
    bundle = (
        f"bundle:\n  name: {s.product}\n\ntargets:\n  dev:\n    mode: development\n"
        "  staging: {}\n  prod:\n    mode: production\n\nresources:\n  jobs:\n"
        f"    {name}_ingest:\n      name: {name}_ingest\n{policy}"
        f"      parameters:\n        - name: checkpoint_every\n"
        f"          default: \"{s.checkpoint_every}\"\n"
        f"        - name: write_mode\n          default: "
        f"\"{'merge' if s.idempotent_writes else 'append'}\"\n"
    )
    mask = (
        f"CREATE FUNCTION {name}.mask_name(v STRING) RETURN\n"
        "  CASE WHEN is_account_group_member('pii-readers') THEN v ELSE 'masked' END;\n"
        f"ALTER TABLE {name}.readings ALTER COLUMN operator_name SET MASK {name}.mask_name;\n"
        if s.pii_mask
        else ""
    )
    grants = (
        f"CREATE SCHEMA IF NOT EXISTS {name};\n"
        f"GRANT USE SCHEMA, SELECT ON SCHEMA {name} TO `{s.team}`;\n{mask}"
    )
    return {"main.tf": main_tf, "databricks.yml": bundle, "unity_catalog.sql": grants}
