import pytest

from pagergate.terraform import TerraformError, pager_handles, read


def test_locals_variables_and_references_are_resolved():
    f = read('''
variable "limit" { default = 7 }
locals {
  svc  = "api"
  page = "@pagerduty-${local.svc}"
}
resource "aws_ecs_service" "api" { name = "api-prod" }
resource "datadog_monitor" "m" {
  name    = "m"
  type    = "metric alert"
  message = <<-EOT
    See https://r.example.com/x
    ${local.page}
  EOT
  query   = "avg(last_5m):avg:x{ecs:${aws_ecs_service.api.name}} > ${var.limit}"
  monitor_thresholds { critical = var.limit }
  tags    = ["service:${local.svc}"]
}''')
    m = f.monitors[0]
    assert m.problem == "" and m.query == "avg(last_5m):avg:x{ecs:api-prod} > 7"
    assert m.critical == 7 and m.service == "api" and pager_handles(m.message, "alert") == ["@pagerduty-api"]
    assert m.line == 8


def test_an_unknown_reference_is_a_problem_of_that_monitor_only():
    f = read('''
resource "datadog_monitor" "a" {
  type  = "query alert"
  query = "avg(last_5m):avg:x{*} > ${var.missing}"
}
resource "datadog_monitor" "b" {
  type  = "log alert"
  query = "logs(\\"x\\").index(\\"*\\").rollup(\\"count\\").last(\\"5m\\") > 5"
}''')
    assert "var.missing" in f.monitors[0].problem
    assert "log alert" in f.monitors[1].problem


def test_broken_text_names_the_line():
    with pytest.raises(TerraformError, match="line 3"):
        read('locals {\n a = 1\n b = = 2\n}')


def test_references_that_point_at_each_other_do_not_hang():
    f = read('locals {\n a = "${local.b}"\n b = "${local.a}"\n}\n'
             'resource "datadog_monitor" "m" {\n type = "query alert"\n query = "${local.a}"\n}')
    assert f.monitors[0].problem


def test_a_repeated_monitor_name_is_refused():
    block = 'resource "datadog_monitor" "m" {\n type = "query alert"\n}\n'
    with pytest.raises(TerraformError, match="twice"):
        read(block + block)


def test_handles_follow_the_conditional_blocks():
    msg = "{{#is_no_data}}@pagerduty-a{{/is_no_data}} {{^is_recovery}}@opsgenie-b{{/is_recovery}} @slack-c"
    assert pager_handles(msg, "alert") == ["@opsgenie-b"]
    assert pager_handles(msg, "no data") == ["@pagerduty-a", "@opsgenie-b"]
