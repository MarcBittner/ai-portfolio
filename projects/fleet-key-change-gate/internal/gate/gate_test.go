package gate

import (
	"encoding/json"
	"os"
	"strings"
	"testing"
	"time"

	"fleetgate/internal/roster"
)

var now = time.Date(2026, 3, 2, 12, 0, 0, 0, time.UTC)

func sample(t *testing.T, name string) []byte {
	t.Helper()
	b, err := os.ReadFile("../../plans/" + name + ".plan.json")
	if err != nil {
		t.Fatal(err)
	}
	return b
}

// startFleet is the list as it stands before any change: one key per sensor, used a moment ago.
func startFleet() Fleet {
	f := Fleet{AsOf: now}
	for _, s := range roster.All() {
		f.Rows = append(f.Rows, Holder{Sensor: s.Name, Customer: s.Customer, Uses: s.KeyID, LastUsed: now.Add(-2 * time.Second),
			CheckIn: s.CheckIn, RenewsWith: s.KeyID, TakesNewKey: s.Kind != roster.Manual})
	}
	return f
}

func check(t *testing.T, plan []byte, f Fleet) Report {
	t.Helper()
	r, err := Check(plan, f, Options{Now: now})
	if err != nil {
		t.Fatal(err)
	}
	return r
}

func names(r Report) map[string]bool {
	out := map[string]bool{}
	for _, f := range r.Findings {
		for _, s := range f.Sensors {
			out[s.Sensor] = true
		}
	}
	return out
}

func finding(t *testing.T, r Report, address string) Finding {
	t.Helper()
	for _, f := range r.Findings {
		if f.Address == address {
			return f
		}
	}
	t.Fatalf("no finding for %s in %+v", address, r.Findings)
	return Finding{}
}

func TestRenameIsRefusedWithTheSensorsNamed(t *testing.T) {
	r := check(t, sample(t, "rename-ingest-users"), startFleet())
	want := "Do not apply. It replaces the sending key of 41 of 60 sensors at 5 customers. The new key can only reach them through the login it breaks."
	if r.Verdict != Refuse || r.Sentence != want {
		t.Fatalf("%s: %s", r.Verdict, r.Sentence)
	}
	got := names(r)
	for _, s := range roster.All() {
		if got[s.Name] == s.Partner {
			t.Errorf("%s: named=%v, partner=%v", s.Name, got[s.Name], s.Partner)
		}
	}
	f := finding(t, r, `aws_iam_access_key.sensor["harbor-07"]`)
	if !f.Bootstrap || len(f.Chain) != 2 {
		t.Fatalf("%+v", f)
	}
	key, user := f.Chain[0], f.Chain[1]
	if key.Attribute != "user" || key.From != "ingest-harbor-07" || key.To != "evidence-harbor-07" {
		t.Errorf("key link: %+v", key)
	}
	if user.Address != `aws_iam_user.sensor["harbor-07"]` || user.Attribute != "name" || user.Action != "update in place" {
		t.Errorf("user link: %+v", user)
	}
	lines := strings.Split(string(sample(t, "rename-ingest-users")), "\n")
	if key.PlanLine < 1 || !strings.Contains(lines[key.PlanLine-1], `"replace_paths"`) {
		t.Errorf("line %d does not hold replace_paths", key.PlanLine)
	}
	if f.Restarted[0] != "kubernetes_deployment_v1.settings" {
		t.Errorf("restarted: %v", f.Restarted)
	}
}

func TestCreateBeforeDestroyIsStillRefused(t *testing.T) {
	r := check(t, sample(t, "rename-create-before-destroy"), startFleet())
	if r.Verdict != Refuse || len(names(r)) != 41 {
		t.Fatalf("%s with %d sensors", r.Verdict, len(names(r)))
	}
	if !strings.Contains(r.Sentence, "Creating the new key first does not help") {
		t.Fatalf("no reason given: %s", r.Sentence)
	}
	if !finding(t, r, `aws_iam_access_key.sensor["harbor-07"]`).CreateBeforeDestroy {
		t.Fatal("not marked")
	}
	if !strings.Contains(strings.Join(r.Notes, "\n"), "may also live on") {
		t.Fatal("nothing said about the key that may survive the rename")
	}
}

func TestATagPasses(t *testing.T) {
	r := check(t, sample(t, "tag-ingest-users"), startFleet())
	if r.Verdict != Pass || len(r.Findings) != 0 {
		t.Fatalf("%s: %s", r.Verdict, r.Sentence)
	}
}

func TestSecretReadOnlyByADeploymentPassesWithANote(t *testing.T) {
	r := check(t, sample(t, "rotate-report-password"), startFleet())
	if r.Verdict != Pass {
		t.Fatalf("%s: %s", r.Verdict, r.Sentence)
	}
	if !strings.Contains(strings.Join(r.Notes, "\n"), "kubernetes_deployment_v1.report") {
		t.Fatalf("no note about the reader: %v", r.Notes)
	}
}

func TestSafeStepOnePasses(t *testing.T) {
	r := check(t, sample(t, "safe-step-1-add"), startFleet())
	if r.Verdict != Pass {
		t.Fatalf("%s: %s", r.Verdict, r.Sentence)
	}
}

func moved(old, fresh time.Duration, except ...string) Fleet {
	f := startFleet()
	for i := range f.Rows {
		h := &f.Rows[i]
		if strings.Contains(strings.Join(except, " "), h.Sensor) {
			continue
		}
		h.LastUsed = now.Add(-old)
		n := *h
		n.Uses, n.RenewsWith, n.LastUsed, n.Replaces = "NEW"+h.Uses, "NEW"+h.Uses, now.Add(-fresh), h.Uses
		f.Rows = append(f.Rows, n)
	}
	return f
}

func TestStepTwoNeedsProof(t *testing.T) {
	plan := sample(t, "safe-step-2-remove")
	if r := check(t, plan, moved(time.Minute, time.Second)); r.Verdict != Pass {
		t.Fatalf("all moved: %s: %s", r.Verdict, r.Sentence)
	}
	r := check(t, plan, moved(time.Minute, time.Second, "tern-05", "quill-03"))
	if r.Verdict != Refuse || len(names(r)) != 2 || !names(r)["tern-05"] || !names(r)["quill-03"] {
		t.Fatalf("%s: %v", r.Verdict, names(r))
	}
	if r := check(t, plan, moved(3*time.Second, time.Second)); r.Verdict != Refuse {
		t.Fatal("accepted although the old keys were used three seconds ago")
	}
	if r := check(t, plan, startFleet()); r.Verdict != Refuse || len(names(r)) != 41 {
		t.Fatal("accepted without any second key")
	}
	unlinked := moved(time.Minute, time.Second)
	for i := range unlinked.Rows {
		unlinked.Rows[i].Replaces = ""
	}
	if r := check(t, plan, unlinked); r.Verdict != Refuse {
		t.Fatal("a second login that nobody calls the replacement was taken as proof")
	}
	stale := moved(time.Minute, time.Second)
	stale.AsOf = now.Add(-time.Hour)
	if r := check(t, plan, stale); r.Verdict != Refuse {
		t.Fatal("accepted on a fleet list that is an hour old")
	}
}

func TestASensorMissingFromTheListIsNotSilentlyPassed(t *testing.T) {
	f := startFleet()
	f.Rows = append(f.Rows[:6], f.Rows[7:]...)
	r := check(t, sample(t, "rename-ingest-users"), f)
	if g := finding(t, r, `aws_iam_access_key.sensor["harbor-07"]`); g.Verdict != Confirm {
		t.Fatalf("harbor-07 is not in the list, and its key got %q: %s", g.Verdict, g.Reason)
	}
}

// A stale export or the list of another fleet names other keys. That is no proof that these keys are free.
func TestAFleetListThatDoesNotFitThePlanIsNotAPass(t *testing.T) {
	f := startFleet()
	for i := range f.Rows {
		f.Rows[i].Uses, f.Rows[i].RenewsWith = "OTHER"+f.Rows[i].Uses, "OTHER"+f.Rows[i].Uses
	}
	for _, name := range []string{"rename-ingest-users", "rename-create-before-destroy", "safe-step-2-remove"} {
		r := check(t, sample(t, name), f)
		if r.Verdict != Confirm || !strings.Contains(r.Sentence, "no sensor in the fleet list uses any aws_iam_access_key.sensor") {
			t.Errorf("%s: %s: %s", name, r.Verdict, r.Sentence)
		}
		if g := finding(t, r, `aws_iam_access_key.sensor["harbor-07"]`); g.Verdict != Confirm {
			t.Errorf("%s: harbor-07: %s", name, g.Verdict)
		}
	}
	// One row that fits another kind of thing, here an address, does not vouch for the keys.
	dns := change("aws_route53_record", "r", []string{"no-op"}, `{"id":"Z","name":"ingest.example.net"}`, `{"name":"ingest.example.net"}`)
	key := change("aws_iam_access_key", "k", []string{"delete", "create"}, `{"id":"KEY1","user":"u"}`, `{"user":"v"}`)
	pod := change("kubernetes_deployment_v1", "d", []string{"update"}, `{"spec":[{"template":[{"a":1}]}]}`, `{"spec":[{"template":[{"a":2}]}]}`)
	reads := map[string]map[string][]string{"kubernetes_deployment_v1.d": {"spec": {"aws_iam_access_key.k.id", "aws_iam_access_key.k"}}}
	if r := check(t, planWith(reads, dns, key, pod), one("ingest.example.net")); r.Verdict != Confirm {
		t.Errorf("a pod reads the key and the list names only an address: %s: %s", r.Verdict, r.Sentence)
	}
	// A plan that only the cluster reads may still pass, but the list is not quoted as proof without a word.
	r := check(t, sample(t, "rotate-report-password"), f)
	if r.Verdict != Pass || !strings.Contains(strings.Join(r.Notes, "\n"), "names no login in this plan") {
		t.Errorf("%s: %v", r.Verdict, r.Notes)
	}
}

func TestATypeWithoutARuleIsNotCalledHarmless(t *testing.T) {
	r := check(t, planOf(change("aws_iot_certificate", "i", []string{"delete"}, `{"id":"x","arn":"arn:odd"}`, `null`)), one("KEY1"))
	if strings.Contains(r.Sentence, "removes no login") || !strings.Contains(r.Sentence, "no rule") {
		t.Errorf("sentence: %s", r.Sentence)
	}
	if c := r.Changes[0]; !strings.Contains(c.UsedBy, "no rule") || c.CanRenew == "Not needed" {
		t.Errorf("row: %+v", c)
	}
}

func TestBootstrapIsAlwaysReported(t *testing.T) {
	for _, renews := range []string{"", "KEY1"} {
		f := Fleet{AsOf: now, Rows: []Holder{{Sensor: "a", Customer: "c", Uses: "KEY1", RenewsWith: renews, CheckIn: time.Minute, TakesNewKey: true}}}
		for _, actions := range [][]string{{"delete", "create"}, {"create", "delete"}, {"delete"}} {
			r := check(t, planOf(change("aws_iam_access_key", "k", actions, `{"id":"KEY1","user":"u","status":"Active"}`, `{"user":"v","status":"Active"}`)), f)
			if r.Verdict != Refuse || !r.Findings[0].Bootstrap {
				t.Errorf("renews=%q %v: %s, bootstrap %v", renews, actions, r.Verdict, r.Findings[0].Bootstrap)
			}
		}
	}
	// Through a second credential that the same plan also breaks.
	f := Fleet{AsOf: now, Rows: []Holder{{Sensor: "a", Customer: "c", Uses: "KEY1", RenewsWith: "CERT1", CheckIn: time.Minute, TakesNewKey: true}}}
	key := change("aws_iam_access_key", "k", []string{"delete", "create"}, `{"id":"KEY1","user":"u"}`, `{"user":"v"}`)
	cert := change("aws_acm_certificate", "enrol", []string{"delete", "create"}, `{"id":"CERT1","arn":"CERT1"}`, `{}`)
	if r := check(t, planOf(key, cert), f); !finding(t, r, "aws_iam_access_key.k").Bootstrap {
		t.Error("the enrolment login dies in the same plan, but it was not reported")
	}
	r := check(t, planOf(key), f)
	if g := finding(t, r, "aws_iam_access_key.k"); g.Bootstrap || r.Verdict != Refuse {
		t.Errorf("a separate enrolment login: still an interruption, but no bootstrap: %+v", g)
	}
}

type rc = map[string]any

func change(typ, name string, actions []string, before, after string) rc {
	var b, a any
	json.Unmarshal([]byte(before), &b)
	json.Unmarshal([]byte(after), &a)
	return rc{"address": typ + "." + name, "mode": "managed", "type": typ, "name": name, "provider_name": "x",
		"change": rc{"actions": actions, "before": b, "after": a, "after_unknown": rc{}}}
}

func planOf(changes ...rc) []byte { return planWith(nil, changes...) }

// planWith takes the configuration as block address -> attribute -> references.
func planWith(config map[string]map[string][]string, changes ...rc) []byte {
	var resources []rc
	for addr, attrs := range config {
		typ, name, _ := strings.Cut(addr, ".")
		ex := rc{}
		for k, refs := range attrs {
			ex[k] = rc{"references": refs}
		}
		resources = append(resources, rc{"address": addr, "mode": "managed", "type": typ, "name": name, "expressions": ex})
	}
	b, _ := json.Marshal(rc{"format_version": "1.2", "terraform_version": "1.17.3", "resource_changes": changes,
		"configuration": rc{"root_module": rc{"resources": resources}}})
	return b
}

func one(uses string) Fleet {
	return Fleet{AsOf: now, Rows: []Holder{{Sensor: "a", Customer: "c", Uses: uses, LastUsed: now, CheckIn: time.Minute, TakesNewKey: true}}}
}

func TestEveryKindOfLogin(t *testing.T) {
	replace, del, update := []string{"delete", "create"}, []string{"delete"}, []string{"update"}
	cases := []struct {
		name string
		uses string
		plan []byte
		want string
	}{
		{"user deleted", "KEY1", planOf(
			change("aws_iam_user", "u", del, `{"id":"u","name":"u"}`, `null`),
			change("aws_iam_access_key", "k", del, `{"id":"KEY1","user":"u"}`, `null`)), Refuse},
		{"key switched off in place", "KEY1", planOf(change("aws_iam_access_key", "k", update,
			`{"id":"KEY1","status":"Active"}`, `{"id":"KEY1","status":"Inactive"}`)), Refuse},
		{"key updated in place without harm", "KEY1", planOf(change("aws_iam_access_key", "k", update,
			`{"id":"KEY1","status":"Active","x":1}`, `{"id":"KEY1","status":"Active","x":2}`)), Pass},
		{"key only forgotten by the state", "KEY1", planOf(change("aws_iam_access_key", "k", []string{"forget"},
			`{"id":"KEY1","user":"u"}`, `null`)), Pass},
		{"certificate from a new private key", "arn:cert", planWith(map[string]map[string][]string{
			"tls_self_signed_cert.c": {"private_key_pem": {"tls_private_key.p.private_key_pem", "tls_private_key.p"}},
			"aws_acm_certificate.a":  {"certificate_body": {"tls_self_signed_cert.c.cert_pem", "tls_self_signed_cert.c"}},
		}, change("tls_private_key", "p", replace, `{"id":"p"}`, `{}`),
			change("tls_self_signed_cert", "c", replace, `{"id":"c"}`, `{}`),
			change("aws_acm_certificate", "a", update, `{"id":"arn:cert","arn":"arn:cert","certificate_body":"A"}`, `{"id":"arn:cert","arn":"arn:cert","certificate_body":"B"}`)), Refuse},
		{"shared password with new keepers", "arn:secret", planWith(map[string]map[string][]string{
			"aws_secretsmanager_secret_version.v": {"secret_string": {"random_password.p.result", "random_password.p"}},
		}, change("random_password", "p", replace, `{"id":"none"}`, `{}`),
			change("aws_secretsmanager_secret_version", "v", replace, `{"id":"arn:secret|1","secret_id":"arn:secret"}`, `{}`)), Refuse},
		{"kms key scheduled for deletion", "arn:kms", planOf(change("aws_kms_key", "k", del, `{"id":"kid","arn":"arn:kms"}`, `null`)), Refuse},
		{"dns name removed", "https://Ingest.example.net:8443", planOf(change("aws_route53_record", "r", del,
			`{"id":"Z_ingest","name":"ingest.example.net","fqdn":"ingest.example.net"}`, `null`)), Refuse},
		{"dns name comes back in the same apply", "ingest.example.net", planOf(change("aws_route53_record", "r", replace,
			`{"id":"Z","name":"ingest.example.net","fqdn":"ingest.example.net"}`, `{"name":"ingest.example.net"}`)), Pass},
		{"load balancer dialled by its own name", "lb-1.elb.example", planOf(change("aws_lb", "l", replace,
			`{"id":"arn:lb","dns_name":"lb-1.elb.example"}`, `{}`)), Refuse},
		{"a type the tool has no rule for, but the fleet list names it", "arn:odd", planOf(change("aws_iot_certificate", "i", del,
			`{"id":"x","arn":"arn:odd"}`, `null`)), Refuse},
		{"unknown user is never safe", "KEY9", planOf(change("aws_iam_access_key", "k", del, `{"id":"KEY1","user":"u"}`, `null`)), Confirm},
		{"reader in the cluster that nobody restarts", "KEY9", planWith(map[string]map[string][]string{
			"kubernetes_deployment_v1.d": {"spec": {"random_id.r.hex", "random_id.r"}},
		}, change("random_id", "r", replace, `{"id":"1"}`, `{}`),
			change("kubernetes_deployment_v1", "d", []string{"no-op"}, `{"spec":[{"template":[{"a":1}]}]}`, `{"spec":[{"template":[{"a":1}]}]}`)), Confirm},
		{"reader whose replica count alone changes is not restarted", "KEY9", planWith(map[string]map[string][]string{
			"kubernetes_deployment_v1.d": {"spec": {"random_id.r.hex", "random_id.r"}},
		}, change("random_id", "r", replace, `{"id":"1"}`, `{}`),
			change("kubernetes_deployment_v1", "d", update, `{"spec":[{"replicas":1,"template":[{"a":1}]}]}`, `{"spec":[{"replicas":2,"template":[{"a":1}]}]}`)), Confirm},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			r := check(t, c.plan, one(c.uses))
			if r.Verdict != c.want {
				t.Fatalf("%s, want %s: %s\n%+v", r.Verdict, c.want, r.Sentence, r.Findings)
			}
			if r.Verdict == Confirm && strings.Contains(strings.ToLower(r.Sentence), "safe") {
				t.Errorf("an unknown user was called safe: %s", r.Sentence)
			}
		})
	}
}

func TestReferencesAreFollowedThroughModules(t *testing.T) {
	plan := []byte(`{"format_version":"1.2","terraform_version":"1.17.3","resource_changes":[
	 {"address":"module.keys[\"eu\"].random_password.p","module_address":"module.keys[\"eu\"]","mode":"managed","type":"random_password","name":"p","change":{"actions":["delete","create"],"before":{"id":"none"},"after":{},"after_unknown":{},"replace_paths":[["keepers"]]}},
	 {"address":"module.app.kubernetes_deployment_v1.d","module_address":"module.app","mode":"managed","type":"kubernetes_deployment_v1","name":"d","change":{"actions":["update"],"before":{"spec":[{"template":[{"a":1}]}]},"after":{"spec":[{"template":[{"a":2}]}]},"after_unknown":{}}}],
	 "configuration":{"root_module":{"module_calls":{
	  "keys":{"source":"./k","module":{"outputs":{"password":{"expression":{"references":["random_password.p.result","random_password.p"]}}},"resources":[{"address":"random_password.p","mode":"managed","type":"random_password","name":"p","expressions":{"keepers":{"references":["var.x"]}}}]}},
	  "app":{"source":"./a","expressions":{"password":{"references":["module.keys.password","module.keys"]}},"module":{"variables":{"password":{}},"resources":[{"address":"kubernetes_deployment_v1.d","mode":"managed","type":"kubernetes_deployment_v1","name":"d","expressions":{"spec":[{"template":[{"env":{"references":["var.password"]}}]}]}}]}}}}}}`)
	r := check(t, plan, Fleet{AsOf: now})
	if r.Verdict != Pass || len(r.Findings) != 1 || len(r.Findings[0].Restarted) != 1 || r.Findings[0].Restarted[0] != "module.app.kubernetes_deployment_v1.d" {
		t.Fatalf("%s %+v", r.Sentence, r.Findings)
	}
}

func TestNamesInTextAreNotReferences(t *testing.T) {
	plan := planOf(change("aws_iam_access_key", "k", []string{"delete"}, `{"id":"KEY1","user":"u"}`, `null`),
		change("aws_s3_object", "note", []string{"no-op"}, `{"id":"o","content":"KEY1 aws_iam_access_key.k"}`, `{"id":"o"}`))
	if r := check(t, plan, Fleet{AsOf: now}); r.Verdict != Confirm {
		t.Fatalf("a text that mentions the key was taken for a user: %s", r.Sentence)
	}
}

func TestSecretsNeverReachTheReport(t *testing.T) {
	for _, name := range []string{"rename-ingest-users", "rename-create-before-destroy", "tag-ingest-users", "rotate-report-password", "safe-step-1-add", "safe-step-2-remove"} {
		b, err := json.Marshal(check(t, sample(t, name), startFleet()))
		if err != nil {
			t.Fatal(err)
		}
		if strings.Contains(string(b), "invented-") {
			t.Errorf("%s: a secret from the plan is in the report", name)
		}
	}
}

func TestBrokenPlansAreErrors(t *testing.T) {
	for _, bad := range []string{``, `{`, `[]`, `{"a":1}`, `{"format_version":"9.0"}`,
		`{"format_version":"1.2","errored":true,"resource_changes":[]}`} {
		if _, err := Check([]byte(bad), Fleet{}, Options{Now: now}); err == nil {
			t.Errorf("accepted %q", bad)
		}
	}
}

func TestFleetListRoundTrip(t *testing.T) {
	f := startFleet()
	var b strings.Builder
	if err := f.Write(&b); err != nil {
		t.Fatal(err)
	}
	g, err := ReadFleet(strings.NewReader(b.String()))
	if err != nil {
		t.Fatal(err)
	}
	if len(g.Rows) != 60 || g.Rows[6] != f.Rows[6] || !g.AsOf.Equal(now) {
		t.Fatalf("got %+v", g.Rows[6])
	}
	for _, bad := range []string{"", "sensor,uses\n", "sensor,customer\na,b\n", "sensor,customer,uses,check_in_seconds\na,b,c,soon\n"} {
		if _, err := ReadFleet(strings.NewReader(bad)); err == nil {
			t.Errorf("accepted %q", bad)
		}
	}
}
