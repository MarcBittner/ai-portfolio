locals {
  family = "redis${split(".", var.engine_version)[0]}"

  # Each entry: value, then why. docs/parameters are on the AWS engine parameter page:
  # https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/ParameterGroups.Engine.html
  # cluster-node-timeout is not listed there as a setting you can change.
  parameters = {
    "cluster-enabled" = {
      value  = "yes"
      reason = "Cluster mode: keys are split over shards and clients must follow redirects."
    }
    "maxmemory-policy" = {
      value  = var.maxmemory_policy
      reason = "volatile-lru evicts only keys with a TTL, so records written without one are not evicted to make room."
    }
    "reserved-memory-percent" = {
      value  = tostring(var.reserved_memory_percent)
      reason = "Room for replica buffers, fragmentation and fork copy-on-write. AWS defaults to 25 and says not to reduce it."
    }
    "cluster-require-full-coverage" = {
      value  = "no"
      reason = "If one shard is down, keys on the other shards are still served."
    }
    "cluster-allow-reads-when-down" = {
      value  = "no"
      reason = "A node that knows the cluster is down does not answer reads that may be stale."
    }
    "repl-backlog-size" = {
      value  = "67108864"
      reason = "64 MiB of write history (our choice), so a replica that drops briefly can resync without a full copy."
    }
    "slowlog-log-slower-than" = {
      value  = "10000"
      reason = "Log commands over 10 ms. The review reads this log."
    }
    "slowlog-max-len" = {
      value  = "128"
      reason = "The review reads the last 128 entries."
    }
    "lazyfree-lazy-eviction" = {
      value  = "yes"
      reason = "Free evicted values in the background, so a large one does not stall the command thread."
    }
    "lazyfree-lazy-expire" = {
      value  = "yes"
      reason = "Same for expired values."
    }
  }

  # No @read category: it would let the review user read values with GET.
  review_access_string = join(" ", [
    "on", "~*", "resetchannels", "-@all",
    "+auth", "+hello", "+ping", "+readonly", "+command", "+client|setname", "+client|setinfo",
    "+info", "+cluster|info", "+cluster|shards", "+cluster|slots", "+cluster|keyslot",
    "+cluster|countkeysinslot", "+slowlog|get", "+scan", "+ttl", "+type", "+memory|usage",
  ])

  review_user_id = "${var.name}-review"

  # ElastiCache names cluster-mode nodes <group>-0001-001.
  nodes = toset(flatten([
    for s in range(1, var.shards + 1) : [
      for n in range(1, var.replicas_per_shard + 2) : format("%s-%04d-%03d", var.name, s, n)
    ]
  ]))

  tags = merge(var.tags, { "managed-by" = "terraform" })
}

resource "aws_elasticache_subnet_group" "this" {
  name       = var.name
  subnet_ids = var.subnet_ids
  tags       = local.tags
}

resource "aws_security_group" "this" {
  name        = "${var.name}-redis"
  description = "Redis clients of ${var.name}"
  vpc_id      = var.vpc_id
  tags        = local.tags
}

resource "aws_vpc_security_group_ingress_rule" "clients" {
  count = length(var.client_security_group_ids)

  security_group_id            = aws_security_group.this.id
  referenced_security_group_id = var.client_security_group_ids[count.index]
  ip_protocol                  = "tcp"
  from_port                    = 6379
  to_port                      = 6379
  description                  = "Redis from an allowed client group"
  tags                         = local.tags
}

resource "aws_elasticache_parameter_group" "this" {
  name        = "${var.name}-${local.family}"
  family      = local.family
  description = "Cluster mode settings for ${var.name}; reasons are in the module source"
  tags        = local.tags

  dynamic "parameter" {
    for_each = local.parameters
    content {
      name  = parameter.key
      value = parameter.value.value
    }
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_elasticache_user" "review" {
  user_id       = local.review_user_id
  user_name     = local.review_user_id
  engine        = "redis"
  access_string = local.review_access_string
  tags          = local.tags

  # The provider refuses authentication_mode together with passwords_wo.
  dynamic "authentication_mode" {
    for_each = var.review_auth == "iam" ? [1] : []
    content {
      type = "iam"
    }
  }

  passwords_wo         = var.review_auth == "password" ? var.review_password : null
  passwords_wo_version = var.review_auth == "password" ? var.review_password_version : null
}

# A Redis OSS user group must hold a user named "default". This one is switched off.
resource "aws_elasticache_user" "default_off" {
  user_id       = "${var.name}-default-off"
  user_name     = "default"
  engine        = "redis"
  access_string = "off -@all"
  tags          = local.tags

  authentication_mode {
    type = "no-password-required"
  }
}

resource "aws_elasticache_user_group" "this" {
  user_group_id = var.name
  engine        = "redis"
  user_ids = concat(
    [aws_elasticache_user.default_off.user_id, aws_elasticache_user.review.user_id],
    var.application_user_ids,
  )
  tags = local.tags
}

resource "aws_elasticache_replication_group" "this" {
  replication_group_id = var.name
  description          = "${var.name}: Redis in cluster mode"
  engine               = "redis"
  engine_version       = var.engine_version
  node_type            = var.node_type
  port                 = 6379

  num_node_groups         = var.shards
  replicas_per_node_group = var.replicas_per_shard

  automatic_failover_enabled = var.automatic_failover_enabled
  multi_az_enabled           = var.multi_az_enabled

  parameter_group_name = aws_elasticache_parameter_group.this.name
  subnet_group_name    = aws_elasticache_subnet_group.this.name
  security_group_ids   = [aws_security_group.this.id]
  user_group_ids       = [aws_elasticache_user_group.this.user_group_id]

  at_rest_encryption_enabled = true
  kms_key_id                 = var.kms_key_id
  transit_encryption_enabled = true
  transit_encryption_mode    = "required"

  snapshot_retention_limit = var.snapshot_retention_days
  apply_immediately        = var.apply_immediately

  tags = local.tags
}
