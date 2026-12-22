mock_provider "aws" {
  mock_resource "aws_security_group" {
    defaults = { id = "sg-0mock" }
  }
}

variables {
  name                      = "lookup-test"
  vpc_id                    = "vpc-0example"
  subnet_ids                = ["subnet-0a", "subnet-0b", "subnet-0c"]
  client_security_group_ids = ["sg-0app"]
  review_password           = "test-only-not-a-secret-0000"
}

run "defaults_are_safe" {
  command = apply

  assert {
    condition     = aws_elasticache_replication_group.this.automatic_failover_enabled && aws_elasticache_replication_group.this.multi_az_enabled
    error_message = "failover and Multi-AZ must be on"
  }
  assert {
    condition     = aws_elasticache_replication_group.this.at_rest_encryption_enabled && aws_elasticache_replication_group.this.transit_encryption_enabled && aws_elasticache_replication_group.this.transit_encryption_mode == "required"
    error_message = "encryption at rest and in transit must be on"
  }
  assert {
    condition     = aws_elasticache_replication_group.this.num_node_groups == 3 && aws_elasticache_replication_group.this.replicas_per_node_group == 1
    error_message = "default shape is 3 shards with 1 replica each"
  }
  assert {
    condition     = contains([for p in aws_elasticache_parameter_group.this.parameter : "${p.name}=${p.value}"], "reserved-memory-percent=25")
    error_message = "reserve must be 25"
  }
  assert {
    condition     = alltrue([for k, p in output.parameter_reasons : length(p.reason) > 20])
    error_message = "every parameter needs a reason"
  }
  assert {
    condition     = length(aws_cloudwatch_metric_alarm.node) == 48
    error_message = "8 alarms on each of 6 nodes"
  }
  assert {
    condition     = length(aws_vpc_security_group_ingress_rule.clients) == 1
    error_message = "one ingress rule per client group"
  }
}

run "review_user_cannot_write_or_read_values" {
  command = plan

  assert {
    condition     = strcontains(output.review_access_string, "-@all") && !strcontains(output.review_access_string, "+@")
    error_message = "start from nothing and grant single commands only"
  }
  assert {
    condition     = length(setintersection(split(" ", output.review_access_string), ["+get", "+set", "+del", "+keys", "+config", "+monitor", "+flushall", "+cluster", "+slowlog", "+client", "+memory"])) == 0
    error_message = "no write, value read, KEYS, CONFIG, MONITOR or whole command families"
  }
  assert {
    condition     = aws_elasticache_user.default_off.access_string == "off -@all"
    error_message = "the default user must be off"
  }
}

run "iam_auth_has_no_password" {
  command = plan
  variables {
    review_auth     = "iam"
    review_password = null
  }
  assert {
    condition     = aws_elasticache_user.review.authentication_mode[0].type == "iam" && aws_elasticache_user.review.user_id == aws_elasticache_user.review.user_name
    error_message = "IAM users need the same id and name"
  }
}

run "alarms_follow_the_shape" {
  command = plan
  variables {
    shards             = 4
    replicas_per_shard = 2
  }
  assert {
    condition     = length(aws_cloudwatch_metric_alarm.node) == 96 && contains(keys(aws_cloudwatch_metric_alarm.node), "lookup-test-0004-003-memory")
    error_message = "one set of alarms per node"
  }
}

run "one_subnet_is_refused" {
  command = plan
  variables {
    subnet_ids = ["subnet-0a"]
  }
  expect_failures = [var.subnet_ids]
}

run "bad_name_is_refused" {
  command = plan
  variables {
    name = "Lookup_Test"
  }
  expect_failures = [var.name]
}
