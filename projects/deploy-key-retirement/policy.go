package main

import (
	"fmt"
	"slices"
	"sort"
	"strings"
)

type Statement struct {
	Actions  []string `json:"actions"`
	Resource string   `json:"resource"`
}

func secretRef(p *Pipeline, name string) string {
	n := p.ID + "/" + strings.ToLower(strings.ReplaceAll(name, "_", "-"))
	if p.Cloud == "GCP" {
		return "projects/" + gcpProject + "/secrets/" + strings.ReplaceAll(n, "/", "-")
	}
	// Secrets Manager appends a random suffix to every secret ARN.
	return arn("secretsmanager", "secret:"+n+"-*")
}

func readSecret(cloud string) string {
	if cloud == "GCP" {
		return "secretmanager.versions.access"
	}
	return "secretsmanager:GetSecretValue"
}

// leastPrivilege grants what the log shows inside the window, plus reading the moved secrets.
func leastPrivilege(p *Pipeline, window int) []Statement {
	by := map[string][]string{}
	for _, c := range p.Calls {
		if c.LastDays <= window && !slices.Contains(by[c.Resource], c.Action) {
			by[c.Resource] = append(by[c.Resource], c.Action)
		}
	}
	for _, s := range p.Secrets {
		by[secretRef(p, s.Name)] = []string{readSecret(p.Cloud)}
	}
	out := make([]Statement, 0, len(by))
	for r, a := range by {
		sort.Strings(a)
		out = append(out, Statement{a, r})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Resource < out[j].Resource })
	return out
}

func allowed(policy []Statement, action, resource string) bool {
	for _, s := range policy {
		if slices.Contains(s.Actions, action) && match(s.Resource, resource) {
			return true
		}
	}
	return false
}

func quoted(v []string) string {
	q := make([]string, len(v))
	for i, s := range v {
		q[i] = fmt.Sprintf("%q", s)
	}
	return strings.Join(q, ", ")
}

func tfName(s string) string { return strings.NewReplacer("-", "_", "/", "_").Replace(s) }

func terraform(p *Pipeline, t Trust, policy []Statement) string {
	var b strings.Builder
	n := tfName(p.ID)
	if p.Cloud == "GCP" {
		cond := fmt.Sprintf("assertion.sub == '%s'", t.Sub)
		if strings.HasSuffix(t.Sub, "*") {
			cond = fmt.Sprintf("assertion.sub.startsWith('%s')", strings.TrimSuffix(t.Sub, "*"))
		}
		kind, who := "principal", "subject/"+t.Sub
		if strings.HasSuffix(t.Sub, "*") {
			kind, who = "principalSet", "*"
		}
		fmt.Fprintf(&b, "resource \"google_iam_workload_identity_pool\" %q {\n  workload_identity_pool_id = %q\n}\n\n", n, p.ID)
		fmt.Fprintf(&b, "resource \"google_iam_workload_identity_pool_provider\" %q {\n  workload_identity_pool_id          = google_iam_workload_identity_pool.%s.workload_identity_pool_id\n  workload_identity_pool_provider_id = \"github\"\n  attribute_condition                = %q\n  attribute_mapping                  = { \"google.subject\" = \"assertion.sub\" }\n  oidc {\n    issuer_uri        = %q\n    allowed_audiences = [%q]\n  }\n}\n\n", n, n, cond, issuer, t.Aud)
		fmt.Fprintf(&b, "resource \"google_service_account\" %q {\n  account_id = \"%s-deploy\"\n}\n\n", n, p.ID)
		fmt.Fprintf(&b, "resource \"google_service_account_iam_member\" \"%s_federation\" {\n  service_account_id = google_service_account.%s.name\n  role               = \"roles/iam.workloadIdentityUser\"\n  member             = \"%s://iam.googleapis.com/${google_iam_workload_identity_pool.%s.name}/%s\"\n}\n", n, n, kind, n, who)
		for i, s := range policy {
			fmt.Fprintf(&b, "\nresource \"google_project_iam_custom_role\" \"%s_%d\" {\n  role_id     = \"%s_%d\"\n  title       = \"%s %d\"\n  permissions = [%s]\n}\n", n, i, n, i, p.ID, i, quoted(s.Actions))
			test := fmt.Sprintf("resource.name == '%s'", s.Resource)
			if strings.HasSuffix(s.Resource, "*") {
				test = fmt.Sprintf("resource.name.startsWith('%s')", strings.TrimSuffix(s.Resource, "*"))
			}
			fmt.Fprintf(&b, "\nresource \"google_project_iam_member\" \"%s_%d\" {\n  project = %q\n  role    = google_project_iam_custom_role.%s_%d.id\n  member  = \"serviceAccount:${google_service_account.%s.email}\"\n  condition {\n    title      = \"one resource\"\n    expression = %q\n  }\n}\n", n, i, gcpProject, n, i, n, test)
		}
		for _, s := range p.Secrets {
			fmt.Fprintf(&b, "\nresource \"google_secret_manager_secret\" \"%s\" {\n  secret_id = %q\n  replication {\n    auto {}\n  }\n}\n", tfName(strings.ToLower(s.Name)), secretRef(p, s.Name)[strings.LastIndex(secretRef(p, s.Name), "/")+1:])
		}
		return b.String()
	}
	op := "StringEquals"
	if strings.Contains(t.Sub, "*") {
		op = "StringLike"
	}
	fmt.Fprintf(&b, "data \"aws_iam_openid_connect_provider\" \"github\" {\n  url = %q\n}\n\n", issuer)
	fmt.Fprintf(&b, "data \"aws_iam_policy_document\" \"%s_trust\" {\n  statement {\n    actions = [\"sts:AssumeRoleWithWebIdentity\"]\n    principals {\n      type        = \"Federated\"\n      identifiers = [data.aws_iam_openid_connect_provider.github.arn]\n    }\n    condition {\n      test     = \"StringEquals\"\n      variable = \"token.actions.githubusercontent.com:aud\"\n      values   = [%q]\n    }\n    condition {\n      test     = %q\n      variable = \"token.actions.githubusercontent.com:sub\"\n      values   = [%q]\n    }\n  }\n}\n\n", n, t.Aud, op, t.Sub)
	fmt.Fprintf(&b, "resource \"aws_iam_role\" %q {\n  name                 = \"%s-deploy\"\n  assume_role_policy   = data.aws_iam_policy_document.%s_trust.json\n  max_session_duration = 3600\n}\n\n", n, p.ID, n)
	fmt.Fprintf(&b, "data \"aws_iam_policy_document\" %q {\n", n)
	for _, s := range policy {
		fmt.Fprintf(&b, "  statement {\n    actions   = [%s]\n    resources = [%q]\n  }\n", quoted(s.Actions), s.Resource)
	}
	fmt.Fprintf(&b, "}\n\nresource \"aws_iam_role_policy\" %q {\n  role   = aws_iam_role.%s.id\n  policy = data.aws_iam_policy_document.%s.json\n}\n", n, n, n)
	for _, s := range p.Secrets {
		fmt.Fprintf(&b, "\nresource \"aws_secretsmanager_secret\" %q {\n  name = \"%s/%s\"\n}\n", tfName(strings.ToLower(s.Name)), p.ID, strings.ToLower(strings.ReplaceAll(s.Name, "_", "-")))
	}
	return b.String()
}

func workflow(p *Pipeline) string {
	var b strings.Builder
	b.WriteString("permissions:\n  id-token: write\n  contents: read\njobs:\n  deploy:\n    environment: " + p.Env + "\n    steps:\n")
	get := ""
	if p.Cloud == "GCP" {
		fmt.Fprintf(&b, "      - uses: google-github-actions/auth@v2\n        with:\n          workload_identity_provider: %s\n          service_account: %s-deploy@%s.iam.gserviceaccount.com\n", gcpProvider(p), p.ID, gcpProject)
		for _, s := range p.Secrets {
			r := secretRef(p, s.Name)
			get += fmt.Sprintf("          gcloud secrets versions access latest --secret=%s\n", r[strings.LastIndex(r, "/")+1:])
		}
	} else {
		fmt.Fprintf(&b, "      - uses: aws-actions/configure-aws-credentials@v4\n        with:\n          role-to-assume: arn:aws:iam::%s:role/%s-deploy\n          aws-region: us-west-2\n          role-duration-seconds: 900\n", account, p.ID)
		for _, s := range p.Secrets {
			get += fmt.Sprintf("          aws secretsmanager get-secret-value --secret-id %s/%s\n", p.ID, strings.ToLower(strings.ReplaceAll(s.Name, "_", "-")))
		}
	}
	b.WriteString("      - name: Read secrets when the job needs them\n        run: |\n" + get)
	return b.String()
}
