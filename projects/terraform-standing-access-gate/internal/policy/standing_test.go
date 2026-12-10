package policy

import (
	"slices"
	"testing"
)

func ids(src string) []string {
	out := []string{}
	for _, f := range Lint([]File{{Path: "a.tf", Content: src}}).Findings {
		out = append(out, f.Rule)
	}
	slices.Sort(out)
	return slices.Compact(out)
}

func TestStanding(t *testing.T) {
	trust := func(cond string) string {
		return `resource "aws_iam_role" "r" {
  max_session_duration = 3600
  assume_role_policy = jsonencode({Statement = [{Effect = "Allow", Action = "sts:AssumeRole", Principal = {AWS = "arn:aws:iam::111122223333:user/dana"}` + cond + `}]})
}`
	}
	for name, c := range map[string]struct {
		src  string
		want []string
	}{
		"user attachment": {`resource "aws_iam_user_policy_attachment" "a" {
  user = "dana"
  policy_arn = "arn:aws:iam::aws:policy/PowerUserAccess"
}`, []string{"STAND001", "STAND004"}},
		"access key":    {`resource "aws_iam_access_key" "k" { user = "dana" }`, []string{"STAND002"}},
		"sso":           {`resource "aws_ssoadmin_account_assignment" "a" { principal_type = "USER" }`, []string{"STAND003"}},
		"long session":  {`resource "aws_iam_role" "r" { max_session_duration = 43200 }`, []string{"STAND005"}},
		"no mfa":        {trust(""), []string{"STAND006"}},
		"mfa false":     {trust(`, Condition = {Bool = {"aws:MultiFactorAuthPresent" = "false"}}`), []string{"STAND006"}},
		"mfa (clean)":   {trust(`, Condition = {Bool = {"aws:MultiFactorAuthPresent" = "true"}}`), []string{}},
		"short (clean)": {`resource "aws_iam_role" "r" { max_session_duration = 3600 }`, []string{}},
	} {
		if got := ids(c.src); !slices.Equal(got, c.want) {
			t.Errorf("%s: got %v want %v", name, got, c.want)
		}
	}
}
