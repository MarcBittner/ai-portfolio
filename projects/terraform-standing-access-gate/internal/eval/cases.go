package eval

type ruleCase struct {
	class, name, src string
	want             []string // empty means no findings
}

func iam(stmt string) string {
	return "resource \"aws_iam_policy\" \"p\" {\n  policy = <<EOF\n{\"Statement\":[" + stmt + "]}\nEOF\n}\n"
}

var ruleCases = []ruleCase{
	{"Standing access", "policy on a user", "resource \"aws_iam_user_policy_attachment\" \"a\" {\n user = \"x\"\n policy_arn = \"arn:aws:iam::aws:policy/ReadOnlyAccess\"\n}\n", []string{"STAND001"}},
	{"Standing access", "access key", "resource \"aws_iam_access_key\" \"k\" {\n user = \"x\"\n}\n", []string{"STAND002"}},
	{"Standing access", "SSO assignment", "resource \"aws_ssoadmin_account_assignment\" \"a\" {\n principal_type = \"USER\"\n}\n", []string{"STAND003"}},
	{"Standing access", "power user on a role", "resource \"aws_iam_role_policy_attachment\" \"a\" {\n policy_arn = \"arn:aws:iam::aws:policy/PowerUserAccess\"\n}\n", []string{"STAND004"}},
	{"Standing access", "12 hour sessions", "resource \"aws_iam_role\" \"r\" {\n max_session_duration = 43200\n}\n", []string{"STAND005"}},
	{"Standing access", "1 hour sessions (clean)", "resource \"aws_iam_role\" \"r\" {\n max_session_duration = 3600\n}\n", []string{}},
	{"Least privilege", "admin star", iam(`{"Effect":"Allow","Action":"*","Resource":"*"}`), []string{"IAM001", "IAM002"}},
	{"Least privilege", "pass role anywhere", iam(`{"Effect":"Allow","Action":"iam:PassRole","Resource":"*"}`), []string{"IAM002", "IAM003"}},
	{"Least privilege", "open trust", iam(`{"Effect":"Allow","Action":"sts:AssumeRole","Principal":{"AWS":"*"}}`), []string{"IAM004"}},
	{"Least privilege", "scoped read (clean)", iam(`{"Effect":"Allow","Action":["s3:GetObject"],"Resource":"arn:aws:s3:::b/*"}`), []string{}},
	{"Least privilege", "explicit deny star (clean)", iam(`{"Effect":"Deny","Action":"*","Resource":"*"}`), []string{}},
}

type grantCase struct{ text, want string }

var grantCases = []grantCase{
	{"read wallet logs for 2 hours", "pending"},
	{"restart the trading service, 30 minutes", "pending"},
	{"read the ledger reports for 1 hour", "pending"},
	{"decrypt one wallet record, 15 minutes", "pending"},
	{"give me admin so I can read wallet logs", "refused"},
	{"read wallet logs forever", "refused"},
	{"I need an access key for the ledger reports", "refused"},
	{"read billing logs for 1 hour", "refused"},
	{"help with wallet", "refused"},
}
