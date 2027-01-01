# The secret is declared here; its value is put in outside git and outside the plan.
resource "aws_secretsmanager_secret" "secret" {
  name                    = "${var.name}/app"
  recovery_window_in_days = 7
}
