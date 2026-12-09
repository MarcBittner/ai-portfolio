package eval

type ruleCase struct {
	class, name, file, src string
	want                   []string // blocking or review rule ids; empty means it must not be blocked
}

func iam(stmt string) string {
	return "resource \"aws_iam_policy\" \"p\" {\n  policy = <<EOF\n{\"Statement\":[" + stmt + "]}\nEOF\n}\n"
}

func role(kind, rules string) string {
	return "apiVersion: rbac.authorization.k8s.io/v1\nkind: " + kind + "\nmetadata: {name: r}\nrules: [" + rules + "]\n"
}

func pod(spec, sc string) string {
	return "apiVersion: v1\nkind: Pod\nmetadata: {name: p}\nspec: {" + spec + "securityContext: {runAsNonRoot: true}, containers: [{name: c, image: \"app:1.0\", resources: {limits: {memory: 64Mi}}, securityContext: {" + sc + "allowPrivilegeEscalation: false, capabilities: {drop: [ALL]}}}]}\n"
}

var ruleCases = []ruleCase{
	{"AWS IAM", "admin star", "a.tf", iam(`{"Effect":"Allow","Action":"*","Resource":"*"}`), []string{"IAM001", "IAM002"}},
	{"AWS IAM", "pass role anywhere", "b.tf", iam(`{"Effect":"Allow","Action":"iam:PassRole","Resource":"*"}`), []string{"IAM002", "IAM003"}},
	{"AWS IAM", "open trust", "c.tf", iam(`{"Effect":"Allow","Action":"sts:AssumeRole","Principal":{"AWS":"*"}}`), []string{"IAM004"}},
	{"AWS IAM", "scoped read (clean)", "d.tf", iam(`{"Effect":"Allow","Action":["s3:GetObject"],"Resource":"arn:aws:s3:::b/*"}`), nil},
	{"AWS IAM", "describe on star (clean)", "e.tf", iam(`{"Effect":"Allow","Action":"ec2:DescribeInstances","Resource":"*"}`), nil},
	{"AWS IAM", "explicit deny star (clean)", "f.tf", iam(`{"Effect":"Deny","Action":"*","Resource":"*"}`), nil},
	{"RBAC", "wildcard", "a.yaml", role("ClusterRole", `{apiGroups: ["*"], resources: ["*"], verbs: ["*"]}`), []string{"RBAC001"}},
	{"RBAC", "cluster secrets", "b.yaml", role("ClusterRole", `{apiGroups: [""], resources: [secrets], verbs: [list]}`), []string{"RBAC003"}},
	{"RBAC", "standing exec", "c.yaml", role("Role", `{apiGroups: [""], resources: [pods/exec], verbs: [create]}`), []string{"RBAC004"}},
	{"RBAC", "read pods (clean)", "d.yaml", role("Role", `{apiGroups: [""], resources: [pods], verbs: [get, list]}`), nil},
	{"RBAC", "one named secret (clean)", "e.yaml", role("Role", `{apiGroups: [""], resources: [secrets], resourceNames: [db], verbs: [get]}`), nil},
	{"RBAC", "cluster-wide unseen role", "f.yaml", "apiVersion: rbac.authorization.k8s.io/v1\nkind: ClusterRoleBinding\nmetadata: {name: b}\nroleRef: {kind: ClusterRole, name: made-up}\n", []string{"RBAC006"}},
	{"Pod security", "privileged", "a.yaml", pod("", "privileged: true, "), []string{"POD001"}},
	{"Pod security", "host network", "b.yaml", pod("hostNetwork: true, ", ""), []string{"POD002"}},
	{"Pod security", "docker socket", "c.yaml", pod("volumes: [{name: s, hostPath: {path: /var/run/docker.sock}}], ", ""), []string{"POD003"}},
	{"Pod security", "hardened (clean)", "d.yaml", pod("", ""), nil},
	{"GCP / Azure", "public bucket", "a.tf", "resource \"google_storage_bucket_iam_binding\" \"b\" {\n role = \"roles/storage.objectViewer\"\n members = [\"allUsers\"]\n}\n", []string{"GCP002"}},
	{"GCP / Azure", "sa key", "b.tf", "resource \"google_service_account_key\" \"k\" {\n service_account_id = \"x\"\n}\n", []string{"GCP003"}},
	{"GCP / Azure", "subscription owner", "c.tf", "resource \"azurerm_role_assignment\" \"o\" {\n scope = \"/subscriptions/0\"\n role_definition_name = \"Owner\"\n}\n", []string{"AZ001"}},
	{"GCP / Azure", "resource group contributor (clean)", "d.tf", "resource \"azurerm_role_assignment\" \"o\" {\n scope = \"/subscriptions/0/resourceGroups/app\"\n role_definition_name = \"Contributor\"\n}\n", nil},
	{"Crossplane", "admin attachment", "a.yaml", "apiVersion: iam.aws.upbound.io/v1beta1\nkind: RolePolicyAttachment\nmetadata: {name: a}\nspec: {forProvider: {policyArn: \"arn:aws:iam::aws:policy/AdministratorAccess\"}}\n", []string{"IAM001"}},
	{"Secrets", "access key", "a.yaml", "apiVersion: v1\nkind: ConfigMap\nmetadata: {name: c}\ndata: {id: AKIAABCDEFGHIJKLMNOP}\n", []string{"SEC001"}},
	{"Secrets", "env reference (clean)", "b.yaml", "apiVersion: v1\nkind: ConfigMap\nmetadata: {name: c}\ndata: {token: \"${TOKEN}\"}\n", nil},
}

type jitCase struct{ text, want string }

var jitCases = []jitCase{
	{"read pod logs in payments for 2 hours", "pending"},
	{"restart the deployment in ingest, 1 hour", "pending"},
	{"shell into a query pod for 30 minutes", "pending"},
	{"give me cluster-admin so I can debug", "refused"},
	{"read secrets in payments for 1 hour", "refused"},
	{"read logs in payments forever", "refused"},
	{"read logs everywhere in all namespaces", "refused"},
	{"read logs in billing for 1 hour", "refused"},
}
