// Package dataset holds the synthetic platform: a day of events, the alerts a SIEM raised on them,
// and the identity, change, baseline and access records an analyst would look up. Nothing here is real.
package dataset

import "time"

type Event struct {
	ID        string            `json:"id"`
	Time      string            `json:"time"`
	Account   string            `json:"account"`
	Source    string            `json:"source"`
	Principal string            `json:"principal"`
	Action    string            `json:"action"`
	Resource  string            `json:"resource"`
	SrcIP     string            `json:"src_ip"`
	Attrs     map[string]string `json:"attrs,omitempty"`
}

type Alert struct {
	ID        string   `json:"id"`
	Rule      string   `json:"rule"`
	Title     string   `json:"title"`
	Severity  string   `json:"siem_severity"`
	Account   string   `json:"account"`
	EventIDs  []string `json:"event_ids"`
	Principal string   `json:"principal"`
}

type Principal struct {
	Name  string `json:"name"`
	Kind  string `json:"kind"`
	Owner string `json:"owner"`
	HR    string `json:"hr_status"`
	MFA   bool   `json:"mfa"`
	Team  string `json:"team"`
}

type Change struct {
	Ref       string `json:"ref"`
	Kind      string `json:"kind"`
	Principal string `json:"principal"`
	Resource  string `json:"resource"`
	Approved  bool   `json:"approved"`
	From      string `json:"from"`
	To        string `json:"to"`
	Note      string `json:"note"`
}

type Grant struct {
	ID        string `json:"id"`
	Principal string `json:"principal"`
	Role      string `json:"role"`
	Account   string `json:"account"`
	Kind      string `json:"kind"`
	Expires   string `json:"expires"`
	LastUsed  int    `json:"last_used_days"`
	Ticket    string `json:"ticket"`
	KeyActive bool   `json:"key_active"`
}

type Set struct {
	Now        string
	InScope    []string
	Events     []Event
	Alerts     []Alert
	Principals map[string]Principal
	Changes    []Change
	Baseline   map[string]float64
	Grants     []Grant
	Exceptions []string
	IPInfo     map[string]string
	Creds      map[string]bool
}

func (s *Set) NowTime() time.Time { t, _ := time.Parse(time.RFC3339, s.Now); return t }

func (s *Set) Event(id string) (Event, bool) {
	for _, e := range s.Events {
		if e.ID == id {
			return e, true
		}
	}
	return Event{}, false
}

func ev(id, t, acct, src, who, act, res, ip string, kv ...string) Event {
	a := map[string]string{}
	for i := 0; i+1 < len(kv); i += 2 {
		a[kv[i]] = kv[i+1]
	}
	return Event{ID: id, Time: "2026-12-01T" + t + "Z", Account: acct, Source: src, Principal: who, Action: act, Resource: res, SrcIP: ip, Attrs: a}
}

const (
	Cust = "prod-custody"
	Pay  = "prod-payments"
)

func Load() *Set {
	s := &Set{Now: "2026-12-01T12:00:00Z", InScope: []string{Cust, Pay}}
	s.Events = []Event{
		ev("e01", "02:14:09", Pay, "cloudtrail", "ci-deploy", "AttachRolePolicy", "role/payments-api", "198.51.100.23", "policy", "AdministratorAccess", "agent", "aws-cli/2.15"),
		ev("e02", "03:41:55", Cust, "cloudtrail", "m.okafor", "PutBucketAcl", "s3://custody-statements-prod", "203.0.113.77", "grantee", "AllUsers", "perm", "READ"),
		ev("e03", "04:05:12", Pay, "eks_audit", "t.larsen", "create", "pod/payments/debug-shell", "10.20.4.18", "privileged", "true", "hostPath", "/", "namespace", "payments", "workload", "debug-shell"),
		ev("e04", "05:30:41", Cust, "eks_audit", "r.haddad", "exec", "pod/custody/signer-0", "10.20.4.31", "container", "signer", "command", "/bin/sh"),
		ev("e05a", "06:02:10", Cust, "idp", "d.vance", "console_login", "aws-console", "93.115.28.4", "country", "RO", "mfa", "reset_then_pass", "device", "new"),
		ev("e05b", "05:54:31", Cust, "idp", "d.vance", "console_login", "aws-console", "198.51.100.88", "country", "US", "mfa", "pass", "device", "known"),
		ev("e06", "07:20:00", Cust, "cloudtrail", "role/signing-service", "Decrypt", "kms/custody-signing-key", "10.20.9.200", "calls_per_hour", "4310", "caller_pod", "unknown-7f3a", "namespace", "default"),
		ev("e07", "08:11:36", Pay, "dlp", "j.morrow", "upload", "drive.example-personal.net/kyc_export.csv", "198.51.100.140", "rows", "4100", "classification", "customer-kyc", "dest_domain", "example-personal.net"),
		ev("e08", "09:03:22", Pay, "ci", "ci-runner", "log_line", "build/payments-api#8841", "10.20.2.9", "pattern", "AKIA-style access key", "key_id", "AKIAEXAMPLEPAY0001", "visibility", "ci-log-org-wide"),
		ev("e09", "10:47:03", Cust, "cloudtrail", "p.nwosu", "AuthorizeSecurityGroupIngress", "sg-0c41/prod-bastion", "203.0.113.50", "port", "22", "cidr", "0.0.0.0/0"),
		ev("d01", "01:00:12", "prod-payments", "eks_audit", "daemonset-controller", "create", "pod/monitoring/node-exporter-x2k", "10.20.1.5", "privileged", "true", "hostPath", "/proc", "namespace", "monitoring", "workload", "node-exporter"),
		ev("d02", "00:00:05", Cust, "cloudtrail", "role/recon-batch", "Decrypt", "kms/custody-ledger-key", "10.20.9.44", "calls_per_hour", "3900", "caller_pod", "recon-nightly-5c", "namespace", "batch"),
		ev("d03", "11:15:48", Cust, "idp", "s.ibarra", "console_login", "aws-console", "185.220.101.9", "country", "NL", "mfa", "pass", "device", "new", "session", "break-glass"),
		ev("n01", "03:00:00", Pay, "cloudtrail", "ci-deploy", "AttachRolePolicy", "role/payments-api", "198.51.100.23", "policy", "ReadOnlyAccess", "agent", "terraform/1.9"),
		ev("n02", "04:30:00", Pay, "eks_audit", "t.larsen", "create", "pod/payments/web-9d", "10.20.4.18", "privileged", "false", "namespace", "payments", "workload", "web"),
		ev("n03", "05:00:00", Cust, "cloudtrail", "role/signing-service", "Decrypt", "kms/custody-signing-key", "10.20.9.201", "calls_per_hour", "96", "caller_pod", "signer-0", "namespace", "custody"),
		ev("n04", "09:30:00", Pay, "dlp", "a.kim", "upload", "drive.corp.internal/report.csv", "10.20.2.77", "rows", "12", "classification", "internal", "dest_domain", "corp.internal"),
	}
	s.Alerts = []Alert{
		{"A01", "iam-admin-attach", "Admin policy attached to payments role", "high", Pay, []string{"e01"}, "ci-deploy"},
		{"A02", "s3-public-acl", "Bucket ACL granted to everyone", "high", Cust, []string{"e02"}, "m.okafor"},
		{"A03", "k8s-privileged-pod", "Privileged pod created in payments", "medium", Pay, []string{"e03"}, "t.larsen"},
		{"A04", "k8s-exec", "Shell opened in the signer pod", "medium", Cust, []string{"e04"}, "r.haddad"},
		{"A05", "privileged-login-anomaly", "Console login from a new country", "high", Cust, []string{"e05a", "e05b"}, "d.vance"},
		{"A06", "kms-decrypt-spike", "Decrypt rate on the signing key", "high", Cust, []string{"e06"}, "role/signing-service"},
		{"A07", "dlp-export", "Customer file sent to a personal drive", "medium", Pay, []string{"e07"}, "j.morrow"},
		{"A08", "ci-secret-leak", "Access key pattern in a CI log", "medium", Pay, []string{"e08"}, "ci-runner"},
		{"A09", "sg-open-world", "SSH opened to the internet", "high", Cust, []string{"e09"}, "p.nwosu"},
		{"A10", "k8s-privileged-pod", "Privileged pod created in monitoring", "medium", Pay, []string{"d01"}, "daemonset-controller"},
		{"A11", "kms-decrypt-spike", "Decrypt rate on the ledger key", "high", Cust, []string{"d02"}, "role/recon-batch"},
		{"A12", "privileged-login-anomaly", "Console login from a new country", "high", Cust, []string{"d03"}, "s.ibarra"},
	}
	p := func(n, kind, owner, hr string, mfa bool, team string) {
		s.Principals[n] = Principal{n, kind, owner, hr, mfa, team}
	}
	s.Principals = map[string]Principal{}
	p("ci-deploy", "service", "platform", "active", true, "platform")
	p("m.okafor", "human", "", "active", true, "payments-eng")
	p("t.larsen", "human", "", "active", true, "payments-eng")
	p("r.haddad", "human", "", "active", true, "sre")
	p("d.vance", "human", "", "active", false, "treasury-ops")
	p("s.ibarra", "human", "", "active", true, "sre")
	p("j.morrow", "human", "", "active", true, "support")
	p("a.kim", "human", "", "active", true, "finance")
	p("p.nwosu", "human", "", "active", true, "sre")
	p("ci-runner", "service", "platform", "active", true, "platform")
	p("role/signing-service", "service", "custody", "active", true, "custody")
	p("role/recon-batch", "service", "finance-eng", "active", true, "finance-eng")
	p("daemonset-controller", "service", "sre", "active", true, "sre")
	p("svc-reporting", "service", "data", "active", true, "data")
	p("l.petrov", "human", "", "terminated", true, "payments-eng")
	p("w.achebe", "human", "", "active", true, "custody")
	p("n.santos", "human", "", "active", true, "sre")
	p("o.ferrari", "human", "", "active", true, "compliance")
	s.Changes = []Change{
		{"CHG-3301", "terraform-apply", "ci-deploy", "role/payments-api", true, "2026-12-01T03:00:00Z", "2026-12-01T03:10:00Z", "scheduled terraform pipeline, ReadOnlyAccess only"},
		{"CHG-3317", "break-glass", "s.ibarra", "aws-console", true, "2026-12-01T11:10:00Z", "2026-12-01T12:10:00Z", "INC-5521 database failover; approved by on-call lead; session recorded"},
		{"CHG-3320", "scheduled-job", "role/recon-batch", "kms/custody-ledger-key", true, "2026-12-01T00:00:00Z", "2026-12-01T00:45:00Z", "nightly ledger reconciliation, signed image, runs in namespace batch"},
		{"CHG-3322", "access-grant", "r.haddad", "pod/custody/signer-0", false, "", "", "no JIT grant on file for signer pods"},
	}
	s.Baseline = map[string]float64{
		"role/signing-service|decrypt_per_hour": 90,
		"role/recon-batch|decrypt_per_hour":     4000,
		"j.morrow|upload_rows_per_day":          15,
	}
	s.Grants = []Grant{
		{"G01", "svc-reporting", "AdministratorAccess", Cust, "standing", "", 3, "", true},
		{"G02", "w.achebe", "CustodyOperator", Cust, "jit", "2026-11-19T18:00:00Z", 12, "ACC-901", true},
		{"G03", "l.petrov", "PaymentsDeployer", Pay, "standing", "", 41, "", true},
		{"G04", "n.santos", "AdministratorAccess", Cust, "jit", "2026-12-01T18:00:00Z", 0, "ACC-944", true},
		{"G05", "o.ferrari", "SecurityAuditReadOnly", Cust, "standing", "", 6, "ACC-310", true},
		{"G06", "ci-deploy", "PaymentsDeployer", Pay, "standing", "", 0, "ACC-100", true},
		{"G07", "t.larsen", "PaymentsDeveloper", Pay, "standing", "", 1, "ACC-205", true},
		{"G08", "r.haddad", "ClusterOperator", Cust, "jit", "2026-12-02T06:00:00Z", 0, "ACC-951", true},
	}
	s.Exceptions = []string{"node-exporter", "fluent-bit", "csi-driver"}
	s.IPInfo = map[string]string{
		"198.51.100.23": "unknown hosting provider, not a CI runner range", "203.0.113.77": "residential ISP, not corporate",
		"10.20.4.18": "internal cluster network", "10.20.4.31": "internal cluster network", "93.115.28.4": "hosting provider, Romania",
		"198.51.100.88": "corporate VPN exit, US", "10.20.9.200": "internal network, namespace default, not the signer subnet",
		"10.20.9.201": "internal network, signer subnet", "10.20.9.44": "internal network, batch subnet",
		"198.51.100.140": "corporate laptop, US", "10.20.2.9": "CI runner range", "203.0.113.50": "residential ISP, not corporate",
		"10.20.1.5": "internal cluster network", "185.220.101.9": "anonymising relay, Netherlands",
	}
	s.Creds = map[string]bool{"AKIAEXAMPLEPAY0001": true}
	return s
}
