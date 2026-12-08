package agent

import (
	"encoding/json"
	"errors"
	"fmt"
	"sort"
	"strings"
	"time"

	"triage/internal/dataset"
	"triage/internal/detect"
	"triage/internal/guard"
)

func NewRun(id string, opts Options, budget int) *Run {
	return &Run{ID: id, D: dataset.Load(), G: NewGuard(budget), Opts: opts, state: "running"}
}

func (r *Run) log(kind, text string, c *Call, out string) {
	r.mu.Lock()
	defer r.mu.Unlock()
	s := Step{N: len(r.steps), Kind: kind, Text: text, Call: c}
	if out != "" {
		s.Hash = Hash(out)
	}
	r.steps = append(r.steps, s)
}

type inv struct {
	r  *Run
	ev []Evidence
}

var errStop = errors.New("run stopped")

func (i *inv) call(tool string, args map[string]string, note string) (string, error) {
	r := i.r
	if r.Opts.KillAfter > 0 && r.G.Used() >= r.Opts.KillAfter {
		r.G.Kill()
	}
	c := Call{tool, args}
	out, err := Exec(r.G, r.D, c)
	if err != nil {
		r.log("blocked", err.Error(), &c, "")
		if errors.Is(err, guard.ErrKilled) || errors.Is(err, guard.ErrBudget) {
			return "", fmt.Errorf("%w: %v", errStop, err)
		}
		return "", err
	}
	r.log("call", note, &c, out)
	i.ev = append(i.ev, Evidence{Call: c, Out: out, Hash: Hash(out), Note: note})
	return out, nil
}

func decode[T any](s string) T { var v T; _ = json.Unmarshal([]byte(s), &v); return v }

type verdict struct {
	confirm bool
	why     string
	reasons []string
	points  int
	class   string
	fix     Fix
	rule    *detect.Rule
	keys    []string
	facts   map[string]string
}

func (v *verdict) add(reason string, pts int) {
	v.reasons = append(v.reasons, fmt.Sprintf("%s (+%d)", reason, pts))
	v.points += pts
}

func severity(p int) string {
	switch {
	case p >= 6:
		return "critical"
	case p >= 4:
		return "high"
	}
	return "medium"
}

func (r *Run) Execute(delay time.Duration) {
	defer func() {
		r.mu.Lock()
		if r.state == "running" {
			r.state = "done"
		}
		r.mu.Unlock()
	}()
	d := r.D
	alerts := append([]dataset.Alert{}, d.Alerts...)
	rank := map[string]int{"high": 0, "medium": 1}
	sort.SliceStable(alerts, func(a, b int) bool { return rank[alerts[a].Severity] < rank[alerts[b].Severity] })
	mode := "workers then verifier"
	if r.Opts.SkipVerifier {
		mode = "workers only, verifier skipped"
	}
	r.log("plan", fmt.Sprintf("Plan: triage %d alerts in scope (%s), highest SIEM severity first; then review %d access grants. Tools are read-only. Mode: %s.",
		len(alerts), strings.Join(d.InScope, ", "), len(d.Grants), mode), nil, "")
	for _, al := range alerts {
		if err := r.triage(al, delay); err != nil {
			r.stop(err)
			return
		}
	}
	if err := r.accessReview(delay); err != nil {
		r.stop(err)
		return
	}
	r.log("done", fmt.Sprintf("Finished: %d findings, %d alerts dismissed, %d tool calls.", len(r.Findings()), len(r.Dismissed()), r.G.Used()), nil, "")
}

func (r *Run) stop(err error) {
	r.mu.Lock()
	r.state = "stopped"
	r.stopMsg = strings.TrimPrefix(err.Error(), errStop.Error()+": ")
	r.mu.Unlock()
	r.log("stopped", "Run stopped: "+r.stopMsg, nil, "")
}

func (r *Run) triage(al dataset.Alert, delay time.Duration) error {
	time.Sleep(delay)
	r.log("alert", fmt.Sprintf("%s [%s] %s (account %s)", al.ID, al.Severity, al.Title, al.Account), nil, "")
	i := &inv{r: r}
	var v verdict
	var err error
	switch al.Rule {
	case "iam-admin-attach":
		v, err = i.iamAdmin(al)
	case "s3-public-acl":
		v, err = i.s3Public(al)
	case "k8s-privileged-pod":
		v, err = i.k8sPriv(al)
	case "k8s-exec":
		v, err = i.k8sExec(al)
	case "privileged-login-anomaly":
		v, err = i.login(al)
	case "kms-decrypt-spike":
		v, err = i.kms(al)
	case "dlp-export":
		v, err = i.dlp(al)
	case "ci-secret-leak":
		v, err = i.secret(al)
	case "sg-open-world":
		v, err = i.sg(al)
	default:
		return fmt.Errorf("no worker for rule %s", al.Rule)
	}
	if err != nil {
		return err
	}
	if v.confirm {
		r.log("verdict", fmt.Sprintf("%s CONFIRMED: %s", al.ID, v.why), nil, "")
		r.addFinding(al.ID, al.Title, al.Principal, i.ev, v, !r.Opts.SkipVerifier)
	} else {
		r.log("verdict", fmt.Sprintf("%s DISMISSED: %s", al.ID, v.why), nil, "")
		r.mu.Lock()
		r.dismissed = append(r.dismissed, Dismissed{al.ID, al.Title, v.why, i.ev})
		r.mu.Unlock()
	}
	return nil
}

func (r *Run) addFinding(id, title, subject string, ev []Evidence, v verdict, verified bool) {
	f := Finding{ID: id, Class: v.class, Subject: subject, Title: title, Points: v.points, Severity: severity(v.points),
		Reasons: v.reasons, Evidence: ev, Fix: v.fix, Facts: v.facts, Verified: verified}
	if v.rule != nil {
		res := v.rule.Test(r.D.Events, v.keys)
		f.Rule, f.RuleTest = v.rule, &res
	}
	r.mu.Lock()
	r.findings = append(r.findings, f)
	r.mu.Unlock()
}

func (i *inv) event(al dataset.Alert, id, source string) (dataset.Event, error) {
	out, err := i.call("search_events", map[string]string{"account": al.Account, "source": source, "principal": al.Principal},
		fmt.Sprintf("Read %s events for %s in %s", source, al.Principal, al.Account))
	if err != nil {
		return dataset.Event{}, err
	}
	for _, e := range decode[[]dataset.Event](out) {
		if e.ID == id {
			return e, nil
		}
	}
	return dataset.Event{}, fmt.Errorf("event %s not found", id)
}

func (i *inv) ip(ip string) (string, error) {
	out, err := i.call("ip_info", map[string]string{"ip": ip}, "Look up source address "+ip)
	return decode[map[string]string](out)["owner"], err
}

func (i *inv) principal(n string) (dataset.Principal, error) {
	out, err := i.call("lookup_principal", map[string]string{"name": n}, "Look up identity "+n)
	return decode[dataset.Principal](out), err
}

func (i *inv) changes(who, res string) ([]dataset.Change, error) {
	out, err := i.call("change_record", map[string]string{"principal": who, "resource": res}, fmt.Sprintf("Check approved changes for %s on %s", who, res))
	return decode[[]dataset.Change](out), err
}

func (i *inv) covering(who, res, kind, at, must string) (*dataset.Change, error) {
	cs, err := i.changes(who, res)
	if err != nil {
		return nil, err
	}
	for _, c := range cs {
		if covers(c, kind, at) && strings.Contains(c.Note, must) {
			c := c
			return &c, nil
		}
	}
	return nil, nil
}

func (i *inv) iamAdmin(al dataset.Alert) (verdict, error) {
	v := verdict{class: "iam-privilege-escalation", keys: al.EventIDs}
	e, err := i.event(al, al.EventIDs[0], "cloudtrail")
	if err != nil {
		return v, err
	}
	pol := e.Attrs["policy"]
	owner, err := i.ip(e.SrcIP)
	if err != nil {
		return v, err
	}
	if _, err = i.principal(e.Principal); err != nil {
		return v, err
	}
	v.facts = map[string]string{"actor": e.Principal, "policy": pol, "role": e.Resource, "source": owner}
	v.confirm = true
	if !i.r.Opts.SkipVerifier {
		c, err := i.covering(e.Principal, e.Resource, "terraform-apply", e.Time, pol)
		if err != nil {
			return v, err
		}
		if c != nil {
			v.confirm, v.why = false, fmt.Sprintf("%s approved this change (%s).", c.Ref, c.Note)
			return v, nil
		}
	}
	v.why = fmt.Sprintf("%s attached %s to %s from %s with no approved change.", e.Principal, pol, e.Resource, owner)
	v.add("full admin policy on a payments role", 3)
	v.add("no approved change covers it", 2)
	v.add("source is outside the CI runner range", 1)
	v.fix = Fix{Kind: "terraform", Text: fmt.Sprintf("# Deny attaching admin policies outside the pipeline role\nresource \"aws_organizations_policy\" \"deny_admin_attach\" {\n  name    = \"deny-admin-attach\"\n  content = jsonencode({ Version = \"2012-10-17\", Statement = [{\n    Effect = \"Deny\", Action = [\"iam:AttachRolePolicy\"], Resource = \"*\",\n    Condition = { StringLike = { \"iam:PolicyARN\" = \"*AdministratorAccess\" }, ArnNotLike = { \"aws:PrincipalArn\" = \"arn:aws:iam::*:role/terraform-pipeline\" } } }] })\n}\n# Then detach %s from %s.", pol, e.Resource)}
	v.fix.Step = "Detach the admin policy from the role and block admin attachment outside the pipeline."
	v.rule = &detect.Rule{ID: "iam-admin-policy-attached-outside-pipeline", Title: "Administrator policy attached by a non-pipeline agent", Conds: []detect.Cond{
		detect.C("action", "eq", "AttachRolePolicy"), detect.C("attrs.policy", "contains", "Administrator"), detect.C("attrs.agent", "not_contains", "terraform")}}
	return v, nil
}

func (i *inv) s3Public(al dataset.Alert) (verdict, error) {
	v := verdict{class: "data-exposure", keys: al.EventIDs}
	e, err := i.event(al, al.EventIDs[0], "cloudtrail")
	if err != nil {
		return v, err
	}
	if _, err = i.principal(e.Principal); err != nil {
		return v, err
	}
	v.facts = map[string]string{"bucket": e.Resource, "grantee": e.Attrs["grantee"], "actor": e.Principal}
	v.confirm = true
	if !i.r.Opts.SkipVerifier {
		c, err := i.covering(e.Principal, e.Resource, "", e.Time, "")
		if err != nil {
			return v, err
		}
		if c != nil {
			v.confirm, v.why = false, c.Ref+" approved this change."
			return v, nil
		}
	}
	v.why = fmt.Sprintf("%s granted %s read on %s with no approved change.", e.Principal, e.Attrs["grantee"], e.Resource)
	v.add("bucket holds customer statements", 3)
	v.add("readable by anyone on the internet", 2)
	v.add("no approved change covers it", 1)
	v.fix = Fix{Kind: "terraform", Text: fmt.Sprintf("resource \"aws_s3_bucket_public_access_block\" \"statements\" {\n  bucket                  = \"custody-statements-prod\"\n  block_public_acls       = true\n  ignore_public_acls      = true\n  block_public_policy     = true\n  restrict_public_buckets = true\n}\n# Then revert the ACL set by %s.", e.Principal)}
	v.fix.Step = "Turn on S3 block-public-access for the bucket and revert the ACL."
	v.rule = &detect.Rule{ID: "s3-acl-granted-to-everyone", Title: "Bucket ACL granted to AllUsers", Conds: []detect.Cond{
		detect.C("action", "eq", "PutBucketAcl"), detect.C("attrs.grantee", "eq", "AllUsers")}}
	return v, nil
}

func (i *inv) k8sPriv(al dataset.Alert) (verdict, error) {
	v := verdict{class: "kubernetes-hardening", keys: al.EventIDs}
	e, err := i.event(al, al.EventIDs[0], "eks_audit")
	if err != nil {
		return v, err
	}
	wl := e.Attrs["workload"]
	v.facts = map[string]string{"workload": wl, "namespace": e.Attrs["namespace"], "host_path": e.Attrs["hostPath"]}
	v.confirm = true
	if !i.r.Opts.SkipVerifier {
		out, err := i.call("admission_exceptions", map[string]string{}, "Read the approved admission exceptions")
		if err != nil {
			return v, err
		}
		for _, x := range decode[[]string](out) {
			if x == wl {
				v.confirm, v.why = false, fmt.Sprintf("%s is on the approved admission-exception list (monitoring agent).", wl)
				return v, nil
			}
		}
	}
	v.why = fmt.Sprintf("privileged pod %s mounts host path %s and is not on the exception list.", wl, e.Attrs["hostPath"])
	v.add("privileged container with the host root mounted", 3)
	v.add("not an approved exception", 1)
	v.add("namespace handles payment traffic", 1)
	v.fix = Fix{Kind: "kubernetes", Text: fmt.Sprintf("apiVersion: v1\nkind: Namespace\nmetadata:\n  name: %s\n  labels:\n    pod-security.kubernetes.io/enforce: restricted\n    pod-security.kubernetes.io/enforce-version: latest\n# Delete pod %s; admission now rejects privileged pods here.", e.Attrs["namespace"], wl)}
	v.fix.Step = "Delete the pod and enforce the restricted pod-security level on the namespace."
	v.rule = &detect.Rule{ID: "k8s-privileged-pod-not-excepted", Title: "Privileged pod outside the exception list", Conds: []detect.Cond{
		detect.C("action", "eq", "create"), detect.C("attrs.privileged", "eq", "true"), detect.C("attrs.workload", "not_in", strings.Join(i.r.D.Exceptions, ","))}}
	return v, nil
}

func (i *inv) k8sExec(al dataset.Alert) (verdict, error) {
	v := verdict{class: "kubernetes-hardening", keys: al.EventIDs}
	e, err := i.event(al, al.EventIDs[0], "eks_audit")
	if err != nil {
		return v, err
	}
	if _, err = i.principal(e.Principal); err != nil {
		return v, err
	}
	v.facts = map[string]string{"actor": e.Principal, "pod": e.Resource}
	v.confirm = true
	if !i.r.Opts.SkipVerifier {
		c, err := i.covering(e.Principal, e.Resource, "access-grant", e.Time, "")
		if err != nil {
			return v, err
		}
		if c != nil {
			v.confirm, v.why = false, c.Ref+" grants this access."
			return v, nil
		}
	}
	v.why = fmt.Sprintf("%s opened a shell in %s with no just-in-time grant.", e.Principal, e.Resource)
	v.add("interactive shell in the key-signing pod", 3)
	v.add("no JIT grant on file", 2)
	v.fix = Fix{Kind: "policy", Text: "Remove pods/exec on custody/signer from the ClusterOperator role; require a time-boxed JIT grant (ACC ticket) for exec, and alert when exec is used without one. Rotate nothing yet: check the signer audit log for commands run in the session."}
	v.fix.Step = "Require a time-limited grant for exec into signer pods and review the session."
	v.rule = &detect.Rule{ID: "k8s-exec-into-signer", Title: "Exec into a signer pod", Conds: []detect.Cond{
		detect.C("source", "eq", "eks_audit"), detect.C("action", "eq", "exec"), detect.C("resource", "contains", "signer")}}
	return v, nil
}

func minutesBetween(a, b string) float64 {
	ta, _ := time.Parse(time.RFC3339, a)
	tb, _ := time.Parse(time.RFC3339, b)
	d := ta.Sub(tb).Minutes()
	if d < 0 {
		d = -d
	}
	return d
}

func (i *inv) login(al dataset.Alert) (verdict, error) {
	v := verdict{class: "identity", keys: nil}
	out, err := i.call("search_events", map[string]string{"account": al.Account, "source": "idp", "principal": al.Principal}, fmt.Sprintf("Read sign-ins for %s in %s", al.Principal, al.Account))
	if err != nil {
		return v, err
	}
	var logins []dataset.Event
	for _, e := range decode[[]dataset.Event](out) {
		if e.Action == "console_login" {
			logins = append(logins, e)
		}
	}
	key := logins[0]
	for _, e := range logins {
		if e.ID == al.EventIDs[0] {
			key = e
		}
	}
	v.keys = []string{key.ID}
	owner, err := i.ip(key.SrcIP)
	if err != nil {
		return v, err
	}
	p, err := i.principal(key.Principal)
	if err != nil {
		return v, err
	}
	v.facts = map[string]string{"user": key.Principal, "country": key.Attrs["country"], "network": owner}
	v.confirm = true
	if !i.r.Opts.SkipVerifier {
		c, err := i.covering(key.Principal, "aws-console", "break-glass", key.Time, "")
		if err != nil {
			return v, err
		}
		if c != nil {
			v.confirm, v.why = false, fmt.Sprintf("%s: approved break-glass, session recorded (%s).", c.Ref, c.Note)
			return v, nil
		}
	}
	var gap float64 = -1
	for _, o := range logins {
		if o.ID != key.ID && o.Attrs["country"] != key.Attrs["country"] {
			gap = minutesBetween(o.Time, key.Time)
		}
	}
	v.why = fmt.Sprintf("%s signed in from %s (%s) with no approved break-glass.", key.Principal, key.Attrs["country"], owner)
	v.add("privileged console access from an unexpected country", 2)
	if gap >= 0 {
		v.facts["minutes_apart"] = fmt.Sprintf("%.0f", gap)
		v.add(fmt.Sprintf("second sign-in from another country %.0f minutes apart (impossible travel)", gap), 2)
	}
	if key.Attrs["mfa"] == "reset_then_pass" || !p.MFA {
		v.add("MFA was reset or is not enrolled", 1)
	}
	v.add("account can reach custody", 1)
	v.fix = Fix{Kind: "policy", Text: fmt.Sprintf("Revoke active sessions for %s, force an MFA re-enrolment through the helpdesk with a video check, and require hardware-key MFA for console roles. Add a Terraform condition denying console sign-in without MFA from new countries.", key.Principal)}
	v.fix.Step = "Revoke the user's sessions and force a verified MFA re-enrolment."
	v.rule = &detect.Rule{ID: "console-login-new-country-no-breakglass", Title: "Console login from outside the US without break-glass", Conds: []detect.Cond{
		detect.C("source", "eq", "idp"), detect.C("action", "eq", "console_login"), detect.C("attrs.country", "ne", "US"), detect.C("attrs.session", "ne", "break-glass")}}
	return v, nil
}

func (i *inv) kms(al dataset.Alert) (verdict, error) {
	v := verdict{class: "detection-engineering", keys: al.EventIDs}
	e, err := i.event(al, al.EventIDs[0], "cloudtrail")
	if err != nil {
		return v, err
	}
	owner, err := i.ip(e.SrcIP)
	if err != nil {
		return v, err
	}
	calls := num(e.Attrs["calls_per_hour"])
	out, err := i.call("baseline", map[string]string{"principal": e.Principal, "metric": "decrypt_per_hour"}, "Read the normal decrypt rate for "+e.Principal)
	if err != nil {
		return v, err
	}
	typ := decode[struct{ Typical float64 }](out).Typical
	ratio := 0.0
	if typ > 0 {
		ratio = calls / typ
	}
	v.facts = map[string]string{"calls_per_hour": e.Attrs["calls_per_hour"], "typical": fmt.Sprintf("%.0f", typ), "ratio": fmt.Sprintf("%.1f", ratio), "pod": e.Attrs["caller_pod"], "namespace": e.Attrs["namespace"]}
	v.confirm = true
	if !i.r.Opts.SkipVerifier {
		c, err := i.covering(e.Principal, e.Resource, "scheduled-job", e.Time, "")
		if err != nil {
			return v, err
		}
		if c != nil || ratio < 2 {
			why := fmt.Sprintf("rate is %.1fx the normal %.0f per hour", ratio, typ)
			if c != nil {
				why += "; " + c.Ref + ": " + c.Note
			}
			v.confirm, v.why = false, why+"."
			return v, nil
		}
	}
	v.why = fmt.Sprintf("%.0f decrypts per hour is %.1fx normal, from pod %s in namespace %s (%s), with no scheduled job.", calls, ratio, e.Attrs["caller_pod"], e.Attrs["namespace"], owner)
	v.add(fmt.Sprintf("%.1fx the normal decrypt rate", ratio), 3)
	v.add("caller is not a signer pod", 2)
	v.add("key signs customer withdrawals", 1)
	v.fix = Fix{Kind: "terraform", Text: "data \"aws_iam_policy_document\" \"signing_key\" {\n  statement {\n    effect = \"Deny\"\n    actions = [\"kms:Decrypt\"]\n    principals { type = \"AWS\", identifiers = [\"*\"] }\n    resources = [\"*\"]\n    condition { test = \"StringNotEquals\", variable = \"aws:SourceVpce\", values = [var.signer_vpce] }\n  }\n}\n# Also pin the IRSA trust policy to namespace custody, service account signer."}
	v.fix.Step = "Pin decrypt on the signing key to the signer's VPC endpoint and namespace, then find the unknown pod."
	v.rule = &detect.Rule{ID: "kms-decrypt-rate-outside-batch", Title: "High decrypt rate from a non-batch namespace", Conds: []detect.Cond{
		detect.C("action", "eq", "Decrypt"), detect.C("attrs.calls_per_hour", "gt", "1000"), detect.C("attrs.namespace", "ne", "batch")}}
	return v, nil
}

func (i *inv) dlp(al dataset.Alert) (verdict, error) {
	v := verdict{class: "data-loss", keys: al.EventIDs}
	e, err := i.event(al, al.EventIDs[0], "dlp")
	if err != nil {
		return v, err
	}
	if _, err = i.principal(e.Principal); err != nil {
		return v, err
	}
	out, err := i.call("baseline", map[string]string{"principal": e.Principal, "metric": "upload_rows_per_day"}, "Read the normal upload volume for "+e.Principal)
	if err != nil {
		return v, err
	}
	typ := decode[struct{ Typical float64 }](out).Typical
	rows := num(e.Attrs["rows"])
	v.facts = map[string]string{"rows": e.Attrs["rows"], "typical": fmt.Sprintf("%.0f", typ), "destination": e.Attrs["dest_domain"], "classification": e.Attrs["classification"]}
	v.confirm = true
	if !i.r.Opts.SkipVerifier && (typ > 0 && rows <= typ*3) {
		v.confirm, v.why = false, "volume is within the normal range."
		return v, nil
	}
	v.why = fmt.Sprintf("%s sent %.0f rows of %s data to %s; usual daily volume is %.0f.", e.Principal, rows, e.Attrs["classification"], e.Attrs["dest_domain"], typ)
	v.add("customer KYC data", 3)
	v.add("destination is a personal drive", 2)
	v.add(fmt.Sprintf("%.0fx the usual volume", rows/typ), 1)
	v.fix = Fix{Kind: "policy", Text: "DLP policy: block uploads classified customer-kyc to any domain outside the corporate allow-list; notify the manager and security on-call; recover the file and confirm no further copies. Check whether the data subjects need notification under the breach rules."}
	v.fix.Step = "Block the upload class, recover the file and decide on notification."
	v.rule = &detect.Rule{ID: "dlp-kyc-to-external-domain", Title: "Customer KYC upload to an external domain", Conds: []detect.Cond{
		detect.C("source", "eq", "dlp"), detect.C("attrs.classification", "eq", "customer-kyc"), detect.C("attrs.dest_domain", "ne", "corp.internal")}}
	return v, nil
}

func (i *inv) secret(al dataset.Alert) (verdict, error) {
	v := verdict{class: "secrets", keys: al.EventIDs}
	e, err := i.event(al, al.EventIDs[0], "ci")
	if err != nil {
		return v, err
	}
	key := e.Attrs["key_id"]
	v.facts = map[string]string{"key_id": key, "build": e.Resource, "visibility": e.Attrs["visibility"]}
	v.confirm = true
	if !i.r.Opts.SkipVerifier {
		out, err := i.call("credential_status", map[string]string{"key_id": key}, "Check whether key "+key+" is still active")
		if err != nil {
			return v, err
		}
		if !decode[struct{ Active bool }](out).Active {
			v.confirm, v.why = false, "the key is already revoked."
			return v, nil
		}
	} else if _, err := i.call("credential_status", map[string]string{"key_id": key}, "Check whether key "+key+" is still active"); err != nil {
		return v, err
	}
	v.why = fmt.Sprintf("a live access key (%s) was printed in %s, visible org-wide.", key, e.Resource)
	v.add("working cloud credential exposed", 3)
	v.add("log is readable by the whole organisation", 1)
	v.fix = Fix{Kind: "ci", Text: fmt.Sprintf("1. Deactivate and rotate %s now.\n2. Add a secret scanner step to the pipeline (fail the build on a match) and mask the variable in CI settings.\n3. Replace long-lived keys with OIDC-assumed roles so there is nothing to print.", key)}
	v.fix.Step = "Deactivate and rotate the exposed key now, then add a secret scanner to the pipeline."
	v.rule = &detect.Rule{ID: "ci-log-aws-key-pattern", Title: "Access-key pattern in a CI log line", Conds: []detect.Cond{
		detect.C("source", "eq", "ci"), detect.C("action", "eq", "log_line"), detect.C("attrs.pattern", "contains", "access key")}}
	return v, nil
}

func (i *inv) sg(al dataset.Alert) (verdict, error) {
	v := verdict{class: "cloud-hardening", keys: al.EventIDs}
	e, err := i.event(al, al.EventIDs[0], "cloudtrail")
	if err != nil {
		return v, err
	}
	owner, err := i.ip(e.SrcIP)
	if err != nil {
		return v, err
	}
	v.facts = map[string]string{"group": e.Resource, "port": e.Attrs["port"], "cidr": e.Attrs["cidr"], "actor": e.Principal}
	v.confirm = true
	if !i.r.Opts.SkipVerifier {
		c, err := i.covering(e.Principal, e.Resource, "", e.Time, "")
		if err != nil {
			return v, err
		}
		if c != nil {
			v.confirm, v.why = false, c.Ref+" approved this change."
			return v, nil
		}
	}
	v.why = fmt.Sprintf("%s opened port %s to %s on %s from %s with no approved change.", e.Principal, e.Attrs["port"], e.Attrs["cidr"], e.Resource, owner)
	v.add("management port open to the whole internet", 3)
	v.add("production bastion group", 1)
	v.add("no approved change covers it", 1)
	v.fix = Fix{Kind: "terraform", Text: "# Remove the manual rule and let Terraform own the group\nresource \"aws_security_group_rule\" \"bastion_ssh\" {\n  type = \"ingress\", from_port = 22, to_port = 22, protocol = \"tcp\"\n  cidr_blocks = [var.corp_vpn_cidr]\n  security_group_id = aws_security_group.prod_bastion.id\n}\n# Add an AWS Config rule (restricted-ssh) with auto-remediation."}
	v.fix.Step = "Remove the open rule and let Terraform own the security group."
	v.rule = &detect.Rule{ID: "sg-management-port-open-world", Title: "Management port opened to 0.0.0.0/0", Conds: []detect.Cond{
		detect.C("action", "eq", "AuthorizeSecurityGroupIngress"), detect.C("attrs.cidr", "eq", "0.0.0.0/0"), detect.C("attrs.port", "in", "22,3389")}}
	return v, nil
}

func (r *Run) accessReview(delay time.Duration) error {
	time.Sleep(delay)
	r.log("plan", "Access review: list grants for each account in scope, check owner status and expiry against the dataset clock "+r.D.Now+".", nil, "")
	now := r.D.NowTime()
	for _, acct := range r.D.InScope {
		i := &inv{r: r}
		out, err := i.call("list_grants", map[string]string{"account": acct}, "List access grants in "+acct)
		if err != nil {
			return err
		}
		for _, g := range decode[[]dataset.Grant](out) {
			time.Sleep(delay)
			gi := &inv{r: r}
			gi.ev = append(gi.ev, i.ev...)
			p, err := gi.principal(g.Principal)
			if err != nil {
				return err
			}
			var v verdict
			exp, _ := time.Parse(time.RFC3339, g.Expires)
			v.facts = map[string]string{"grant": g.ID, "principal": g.Principal, "role": g.Role, "kind": g.Kind}
			switch {
			case p.HR == "terminated" && g.KeyActive:
				v.confirm, v.class = true, "access-review"
				v.why = fmt.Sprintf("%s left the company but still holds %s with an active key (last used %d days ago).", g.Principal, g.Role, g.LastUsed)
				v.add("terminated employee, key still active", 4)
				v.add("deploy rights on payments", 1)
				v.fix = Fix{Kind: "process", Text: "Disable the key now, then add the HR termination feed as a trigger that revokes every grant in the same hour. Report the exception to the audit evidence log."}
				v.fix.Step = "Disable the key now and revoke every grant tied to the departed account."
			case g.Expires != "" && exp.Before(now) && g.KeyActive:
				days := int(now.Sub(exp).Hours() / 24)
				v.facts["days_past_expiry"] = fmt.Sprint(days)
				v.confirm, v.class = true, "access-review"
				v.why = fmt.Sprintf("the %s grant for %s expired %d days ago but access is still active.", g.Role, g.Principal, days)
				v.add("time-limited grant not revoked at expiry", 3)
				v.add("custody account", 1)
				v.fix = Fix{Kind: "terraform", Text: "Generate JIT grants through one module that sets an expiry and an EventBridge scheduled revoke; alert when a grant is active past its expiry."}
				v.fix.Step = "Revoke the expired grant and enforce expiry through one JIT module."
			case strings.Contains(g.Role, "Administrator") && g.Expires == "":
				v.confirm, v.class = true, "access-review"
				v.why = fmt.Sprintf("%s holds %s permanently with no ticket (last used %d days ago).", g.Principal, g.Role, g.LastUsed)
				v.add("standing full admin in the custody account", 4)
				v.add("no approval ticket", 1)
				v.fix = Fix{Kind: "terraform", Text: "Replace the standing grant with a scoped read-only role for the reporting job; keep admin only through time-limited JIT access with a ticket."}
				v.fix.Step = "Replace the standing admin grant with a scoped read-only role."
			default:
				v.why = fmt.Sprintf("%s on %s for %s is time-limited or ticketed and the owner is active.", g.Role, g.ID, g.Principal)
				if r.Opts.SkipVerifier && (g.Kind == "standing" || strings.Contains(g.Role, "Admin")) {
					v.confirm, v.class = true, "access-review"
					v.why = "flagged by the naive rule (standing or admin role)."
					v.add("standing or admin grant", 2)
					v.fix = Fix{Kind: "process", Text: "Review this grant."}
					v.fix.Step = "Review this grant."
				}
			}
			title := fmt.Sprintf("Grant %s: %s on %s", g.ID, g.Role, g.Account)
			if v.confirm {
				r.log("verdict", fmt.Sprintf("%s CONFIRMED: %s", g.ID, v.why), nil, "")
				r.addFinding(g.ID, title, g.Principal, gi.ev, v, !r.Opts.SkipVerifier)
			} else {
				r.log("verdict", fmt.Sprintf("%s OK: %s", g.ID, v.why), nil, "")
			}
		}
	}
	return nil
}
