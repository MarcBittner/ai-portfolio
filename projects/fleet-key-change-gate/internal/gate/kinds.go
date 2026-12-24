package gate

import (
	"net/url"
	"reflect"
	"strings"

	tfjson "github.com/hashicorp/terraform-json"
)

// A credential is a resource type whose value or address somebody outside may hold.
type credential struct {
	label string   // "sending key"
	ids   []string // attributes that a fleet list can name
	// inPlace tells whether an update without replacement also breaks the old value.
	inPlace func(before, after, unknown map[string]any) bool
}

func changed(attrs ...string) func(b, a, u map[string]any) bool {
	return func(b, a, u map[string]any) bool {
		for _, k := range attrs {
			if u[k] == true || !reflect.DeepEqual(b[k], a[k]) {
				return true
			}
		}
		return false
	}
}

func switchedOff(attr string, off any) func(b, a, u map[string]any) bool {
	return func(b, a, _ map[string]any) bool { return a[attr] == off && b[attr] != off }
}

var (
	generated  = credential{label: "shared password"}
	cert       = credential{label: "certificate login", ids: []string{"id"}}
	balancer   = credential{label: "address they dial", ids: []string{"id", "arn", "dns_name"}}
	kubeSecret = credential{label: "shared password", ids: []string{"id"}, inPlace: changed("data", "binary_data", "data_wo_revision")}
	workloads  = map[string]bool{
		"kubernetes_deployment": true, "kubernetes_deployment_v1": true, "kubernetes_stateful_set": true, "kubernetes_stateful_set_v1": true,
		"kubernetes_daemonset": true, "kubernetes_daemon_set_v1": true, "aws_ecs_service": true, "aws_instance": true, "aws_lambda_function": true,
	}
)

var credentials = map[string]credential{
	"aws_iam_access_key":        {"sending key", []string{"id", "user"}, switchedOff("status", "Inactive")},
	"aws_iam_user":              {"sending key", []string{"name", "arn", "unique_id"}, nil},
	"tls_private_key":           {label: "certificate login", ids: []string{"id"}},
	"tls_self_signed_cert":      cert,
	"tls_locally_signed_cert":   cert,
	"aws_acm_certificate":       {"certificate login", []string{"id", "arn"}, changed("certificate_body", "private_key")},
	"random_password":           generated,
	"random_id":                 generated,
	"aws_secretsmanager_secret": {label: "shared password", ids: []string{"id", "arn", "name"}},
	"aws_secretsmanager_secret_version": {"shared password", []string{"id", "arn", "secret_id"},
		changed("secret_string", "secret_binary", "secret_string_wo_version")},
	"kubernetes_secret":    kubeSecret,
	"kubernetes_secret_v1": kubeSecret,
	"aws_kms_key":          {"encryption key", []string{"id", "arn", "key_id"}, switchedOff("is_enabled", false)},
	"aws_route53_record":   {label: "address they dial", ids: []string{"id", "name", "fqdn"}},
	"aws_lb":               balancer,
	"aws_alb":              balancer,
	"aws_elb":              balancer,
}

// anything is used for a type without a rule when the fleet list names it.
var anything = credential{label: "login or address", ids: []string{"id", "arn", "name", "dns_name", "fqdn"}}

// fieldLogin lists what devices log in with and a fleet list can name. That a pod reads it too is then no
// proof that nobody else does.
var fieldLogin = map[string]bool{"aws_iam_access_key": true, "aws_iam_user": true, "aws_acm_certificate": true}

func isDNS(typ string) bool { return typ == "aws_route53_record" }

// plain makes host names comparable: no scheme, port, path, final dot or capitals.
func plain(s string) string {
	s = strings.TrimSpace(s)
	if strings.Contains(s, "://") {
		if u, err := url.Parse(s); err == nil {
			s = u.Hostname()
		}
	}
	if strings.Contains(s, ".") && !strings.ContainsAny(s, "/[") {
		if host, port, ok := strings.Cut(s, ":"); ok && strings.Trim(port, "0123456789") == "" {
			s = host
		}
		s = strings.ToLower(strings.TrimSuffix(s, "."))
	}
	return s
}

func object(v any) map[string]any {
	m, _ := v.(map[string]any)
	return m
}

// restarts tells whether this change makes a workload start again and read its secrets anew.
func restarts(r *tfjson.ResourceChange) bool {
	c := r.Change
	if c == nil {
		return false
	}
	if c.Actions.Create() || c.Actions.Replace() {
		return true
	}
	if !c.Actions.Update() {
		return false
	}
	before, after, unknown := object(c.Before), object(c.After), object(c.AfterUnknown)
	switch {
	case r.Type == "aws_ecs_service":
		return changed("task_definition")(before, after, unknown) || after["force_new_deployment"] == true
	case r.Type == "aws_lambda_function":
		return true
	case r.Type == "aws_instance":
		return false
	}
	b, a, u := podTemplate(before), podTemplate(after), podTemplate(unknown)
	return hasTrue(u) || differs(b, a)
}

func podTemplate(m map[string]any) any {
	spec, _ := m["spec"].([]any)
	if len(spec) == 0 {
		return nil
	}
	return object(spec[0])["template"]
}

func hasTrue(v any) bool {
	switch v := v.(type) {
	case bool:
		return v
	case map[string]any:
		for _, x := range v {
			if hasTrue(x) {
				return true
			}
		}
	case []any:
		for _, x := range v {
			if hasTrue(x) {
				return true
			}
		}
	}
	return false
}

// differs treats null, "", 0, false and empty lists as the same, as the Kubernetes provider does.
func differs(a, b any) bool {
	if empty(a) && empty(b) {
		return false
	}
	switch a := a.(type) {
	case map[string]any:
		bm := object(b)
		for k := range a {
			if differs(a[k], bm[k]) {
				return true
			}
		}
		for k := range bm {
			if _, ok := a[k]; !ok && !empty(bm[k]) {
				return true
			}
		}
		return bm == nil
	case []any:
		bl, ok := b.([]any)
		if !ok || len(a) != len(bl) {
			return true
		}
		for i := range a {
			if differs(a[i], bl[i]) {
				return true
			}
		}
		return false
	}
	return !reflect.DeepEqual(a, b)
}

func empty(v any) bool {
	switch v := v.(type) {
	case nil:
		return true
	case string:
		return v == ""
	case bool:
		return !v
	case float64:
		return v == 0
	case []any:
		return len(v) == 0
	case map[string]any:
		return len(v) == 0
	}
	return false
}
