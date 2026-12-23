resource "okta_group" "engineering" {
  name = "engineering"
}

resource "okta_group" "bioinformatics" {
  name = "bioinformatics"
}

resource "okta_group" "it" {
  name = "it"
}

resource "okta_group" "contractors" {
  name = "contractors"
}

resource "okta_group" "aws_admins" {
  name = "aws-admins"
}

resource "okta_group_memberships" "aws_admins" {
  group_id = okta_group.aws_admins.id
  users    = ["lena.hruska", "minh.tran"]
}

resource "okta_group_rule" "engineering" {
  name             = "dept-engineering"
  expression_value = "user.department==\"Engineering\""
  group_assignments = [okta_group.engineering.id]
}

resource "okta_group_rule" "bioinformatics" {
  name             = "dept-bioinformatics"
  expression_value = "user.department==\"Bioinformatics\""
  group_assignments = [okta_group.bioinformatics.id]
}

resource "okta_group_rule" "it" {
  name             = "dept-it"
  expression_value = "user.department==\"IT\""
  group_assignments = [okta_group.it.id]
}

resource "okta_group_rule" "contractors" {
  name             = "type-contractor"
  expression_value = "user.userType==\"Contractor\""
  group_assignments = [okta_group.contractors.id]
}

resource "okta_app_group_assignment" "github_engineering" {
  app_id   = data.okta_app.github.id
  group_id = okta_group.engineering.id
}

resource "okta_app_group_assignment" "github_bioinformatics" {
  app_id   = data.okta_app.github.id
  group_id = okta_group.bioinformatics.id
}

resource "okta_app_group_assignment" "atlassian_engineering" {
  app_id   = data.okta_app.atlassian.id
  group_id = okta_group.engineering.id
}

resource "okta_app_group_assignment" "atlassian_it" {
  app_id   = data.okta_app.atlassian.id
  group_id = okta_group.it.id
}

resource "okta_app_group_assignment" "tableau_bioinformatics" {
  app_id   = data.okta_app.tableau.id
  group_id = okta_group.bioinformatics.id
}

resource "okta_app_group_assignment" "slack_bioinformatics" {
  app_id   = data.okta_app.slack.id
  group_id = okta_group.bioinformatics.id
}

resource "okta_app_group_assignment" "slack_engineering" {
  app_id   = data.okta_app.slack.id
  group_id = okta_group.engineering.id
}

resource "okta_app_group_assignment" "slack_it" {
  app_id   = data.okta_app.slack.id
  group_id = okta_group.it.id
}

resource "okta_app_group_assignment" "slack_contractors" {
  app_id   = data.okta_app.slack.id
  group_id = okta_group.contractors.id
}

resource "okta_app_group_assignment" "google_engineering" {
  app_id   = data.okta_app.google_workspace.id
  group_id = okta_group.engineering.id
}

resource "okta_app_group_assignment" "google_bioinformatics" {
  app_id   = data.okta_app.google_workspace.id
  group_id = okta_group.bioinformatics.id
}

resource "okta_app_group_assignment" "google_it" {
  app_id   = data.okta_app.google_workspace.id
  group_id = okta_group.it.id
}

resource "okta_app_group_assignment" "aws_admins" {
  app_id   = data.okta_app.aws.id
  group_id = okta_group.aws_admins.id
}

resource "okta_app_signon_policy_rule" "github" {
  name        = "github-signon"
  policy_id   = data.okta_app.github.sign_on_policy_id
  factor_mode = "2FA"
}

resource "okta_app_signon_policy_rule" "aws" {
  name        = "aws-signon"
  policy_id   = data.okta_app.aws.sign_on_policy_id
  factor_mode = "2FA"
}
