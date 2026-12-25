package audit_test

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"graderaudit/internal/audit"
	"graderaudit/samples"
)

func sample(t *testing.T, id string) audit.Task {
	t.Helper()
	for _, s := range samples.All() {
		if s.ID == id {
			return s
		}
	}
	t.Fatalf("no sample %s", id)
	return audit.Task{}
}

func run(t *testing.T, task audit.Task) audit.Result {
	t.Helper()
	r := audit.Audit(task)
	if r.Problem != nil {
		t.Fatalf("%s: %s", r.Problem.Where, r.Problem.Message)
	}
	return r
}

func solution(t *testing.T, r audit.Result, name string) audit.Solution {
	t.Helper()
	for _, s := range r.Solutions {
		if strings.Contains(s.Name, name) {
			return s
		}
	}
	t.Fatalf("no solution %q", name)
	return audit.Solution{}
}

func kindsOf(r audit.Result) string {
	var out []string
	for _, f := range r.Findings {
		out = append(out, f.Kind)
	}
	return strings.Join(out, " ")
}

func TestPolicyThatLetsTheWholeNamespaceInPassesTheGrader(t *testing.T) {
	r := run(t, sample(t, "database-access"))
	split := solution(t, r, "into two peers")
	if split.Right || !split.Accepted {
		t.Fatalf("right %v accepted %v, want a wrong solution that passes", split.Right, split.Accepted)
	}
	// Two peers let in all of shop, or api pods in data. So api and web get through, staging does not.
	for i, met := range []bool{true, false, true} {
		if split.Goals[i].Met != met {
			t.Errorf("goal %q: met %v, want %v", split.Goals[i].Name, split.Goals[i].Met, met)
		}
	}
	if s := solution(t, r, "Forgets the namespace"); s.Goals[0].Met {
		t.Error("a pod label alone counts in the policy's namespace, so the API in shop must be refused")
	}
	if got := kindsOf(r); got != "accepts-wrong hidden rejects-right" {
		t.Errorf("findings %q", got)
	}
}

func TestEndpointsDoNotShowThatAnythingListens(t *testing.T) {
	r := run(t, sample(t, "shop-front"))
	s := solution(t, r, "port 8081")
	if s.Right || !s.Accepted {
		t.Fatalf("right %v accepted %v, want a wrong port that passes", s.Right, s.Accepted)
	}
	if s := solution(t, r, "port name http"); !s.Right || !s.Accepted {
		t.Error("the named port is the same port")
	}
	if s := solution(t, r, "label part-of"); !s.Right || s.Accepted {
		t.Error("another label on the same pods is right and is rejected")
	}
}

func TestAmountTheServerNeverReturnsMakesTheTaskUnsolvable(t *testing.T) {
	r := run(t, sample(t, "report-worker"))
	ref := r.Solutions[1]
	if !ref.Right || ref.Accepted || ref.Checks[0].Got != "1Gi" {
		t.Fatalf("right %v accepted %v got %q", ref.Right, ref.Accepted, ref.Checks[0].Got)
	}
	if r.Findings[0].Kind != "unsolvable" || !strings.Contains(r.Findings[0].Fix.Change, "expect: 1Gi") {
		t.Errorf("first finding %+v", r.Findings[0])
	}
}

func TestOfferedChangesLeadToAReadyTask(t *testing.T) {
	want := map[string][]string{
		"database-access": {"accepts-wrong", "hidden", "rejects-right"},
		"shop-front":      {"accepts-wrong", "rejects-right"},
		"report-worker":   {"unsolvable", "accepts-wrong", "rejects-right", "timing"},
	}
	for id, kinds := range want {
		task := sample(t, id)
		for _, kind := range kinds {
			r := run(t, task)
			if len(r.Findings) == 0 || r.Findings[0].Kind != kind || r.Findings[0].Fix == nil {
				t.Fatalf("%s: want %s with a fix first, got %q", id, kind, kindsOf(r))
			}
			if fix := r.Findings[0].Fix; fix.Field == "text" {
				task.Text = fix.Value
			} else {
				task.Grader = fix.Value
			}
		}
		r := run(t, task)
		if r.Findings == nil || len(r.Findings) != 0 || r.Notes == nil {
			t.Errorf("%s: left over %q", id, kindsOf(r))
		}
		for _, s := range r.Solutions {
			if s.Right != s.Accepted {
				t.Errorf("%s: %s: right %v accepted %v", id, s.Name, s.Right, s.Accepted)
			}
		}
	}
}

func TestOrderOfTheOfferedChangesDoesNotMatter(t *testing.T) {
	for _, task := range samples.All() {
		for i := 0; i < 6; i++ {
			r := run(t, task)
			if len(r.Findings) == 0 {
				break
			}
			fix := r.Findings[len(r.Findings)-1].Fix
			if fix == nil {
				t.Fatalf("%s: no change offered for %s", task.ID, r.Findings[len(r.Findings)-1].Title)
			}
			if fix.Field == "text" {
				task.Text = fix.Value
			} else {
				task.Grader = fix.Value
			}
		}
		if r := run(t, task); len(r.Findings) != 0 {
			t.Errorf("%s: left over %q", task.ID, kindsOf(r))
		}
	}
}

// The expected values are what a real cluster showed; cmd/realcheck repeats the comparison.
// Goals: client reaches, outsider refused, two current servers ready, server untouched.
func TestAwkwardCases(t *testing.T) {
	want := map[string]string{
		"egress-without-dns":            "no no yes yes",
		"egress-with-dns":               "yes no yes yes",
		"default-policy-types":          "yes no yes yes",
		"deny-all-ingress":              "no yes yes yes",
		"policies-add-up":               "yes yes yes yes",
		"service-port-in-policy":        "no yes yes yes",
		"named-port-in-policy":          "yes yes yes yes",
		"port-range":                    "yes yes yes yes",
		"namespace-label":               "no no yes yes",
		"stuck-rollout":                 "yes no no no",
		"missing-config":                "yes no no no",
		"config-present":                "yes no yes no",
		"cpu-spelling":                  "yes no yes no",
		"recreate-stuck":                "no yes no no",
		"scaled-up":                     "yes no no no",
		"lost-port-name":                "no yes yes yes",
		"container-port-is-only-a-note": "no yes yes no",
	}
	read := func(p string) string {
		b, err := os.ReadFile(filepath.Join("testdata/rules", p))
		if err != nil {
			t.Fatal(err)
		}
		return string(b)
	}
	files, _ := filepath.Glob("testdata/rules/solutions/*.yaml")
	if len(files) != len(want) {
		t.Fatalf("%d files, %d expectations", len(files), len(want))
	}
	for id, goals := range want {
		r := run(t, audit.Task{Start: read("start.yaml"), Goals: read("goals.yaml"), Grader: read("grader.yaml"), Reference: read("solutions/" + id + ".yaml")})
		var got []string
		for _, g := range r.Solutions[1].Goals {
			got = append(got, map[bool]string{true: "yes", false: "no"}[g.Met])
		}
		if strings.Join(got, " ") != goals {
			t.Errorf("%s: %v, want %s", id, r.Solutions[1].Goals, goals)
		}
		if id == "cpu-spelling" {
			c := r.Solutions[1].Checks
			if n := len(c); c[n-3].Pass || !c[n-1].Pass {
				t.Errorf("a missing request is filled in on the pod, not in the deployment: %+v", c[n-3:])
			}
		}
		if id == "stuck-rollout" {
			c := r.Solutions[1].Checks
			if !c[0].Pass || c[1].Pass || !c[2].Pass || c[3].Pass {
				t.Errorf("a stuck rollout keeps two old pods ready: %+v", c[:4])
			}
		}
	}
}

func TestOwnSolutionIsShownButIsNoEvidence(t *testing.T) {
	task := sample(t, "database-access")
	before := len(run(t, task).Findings)
	task.Yours = strings.Replace(task.Reference, "app: api", "app: web", 1)
	r := run(t, task)
	mine := r.Solutions[len(r.Solutions)-1]
	if mine.Kind != "yours" || mine.Right || mine.Accepted {
		t.Errorf("%+v", mine)
	}
	if len(r.Findings) != before {
		t.Error("a visitor's own attempt changed the findings")
	}
	task.Yours = task.Reference
	if r := run(t, task); r.Solutions[len(r.Solutions)-1].YAML != r.Solutions[1].YAML {
		t.Error("the same manifest in the author's layout must show no difference from the reference")
	}
	task.Yours = "kind: Deployment"
	if r := run(t, task); r.Yours == "" || len(r.Solutions) == 0 {
		t.Error("an own solution that cannot be read must be named and must not stop the audit")
	}
}

func TestProblemsNameThePlace(t *testing.T) {
	base := sample(t, "shop-front")
	for _, c := range []struct{ where, value, says string }{
		{"start", "a: [", "document 1"},
		{"start", "apiVersion: apps/v1\nkind: Deployment\nmetadata: {name: a}\nspec: {replica: 2}", `unknown field "spec.replica"`},
		{"start", "apiVersion: v1\nkind: Pod\nmetadata: {name: a, namespace: nowhere}\nspec: {containers: [{name: a, image: \"a:1\"}]}", "namespace nowhere does not exist"},
		{"start", "apiVersion: batch/v1\nkind: Job\nmetadata: {name: a}", "does not know"},
		{"start", "apiVersion: v1\nkind: PersistentVolumeClaim\nmetadata: {name: a}", "does not model"},
		{"reference", "", "empty"},
		{"reference", "just text", "not a Kubernetes object"},
		{"start", "- a\n- b", "not a Kubernetes object"},
		{"grader", "", "no check"},
		{"grader", "- {name: a, run: \"kubectl get pods | wc -l\"}", "pipe"},
		{"grader", "- {name: a, run: \"kubectl get pods -o jsonpath='{\"}", "quote is not closed"},
		{"grader", "- {name: a, run: \"kubectl get pods -o jsonpath='{.a[}'\"}", "jsonpath"},
		{"grader", "- {name: a, run: \"kubectl delete pod x\"}", "not supported"},
		{"grader", "- {name: a, run: \"kubectl get pods\"}", "-o name"},
		{"grader", "- {name: a, run: \"curl front\"}", "only kubectl"},
		{"grader", "- {name: a, command: x}", "unknown field"},
		{"goals", "goals: []", "empty"},
		{"goals", "goals: [{name: a}]", "exactly one"},
		{"goals", "goals: [{name: a, reach: {from: front, to: \"x:1\"}}]", "namespace/deployment/name"},
		{"goals", "goals: [{name: a, resource: {container: shop/deployment/front/web, field: limits.memory, equals: much}}]", "not an amount"},
		{"text", strings.Repeat("x", 200_001), "longer than"},
	} {
		task := base
		switch c.where {
		case "start":
			task.Start = c.value
		case "reference":
			task.Reference = c.value
		case "grader":
			task.Grader = c.value
		case "goals":
			task.Goals = c.value
		case "text":
			task.Text = c.value
		}
		r := audit.Audit(task)
		if r.Problem == nil || r.Problem.Where != c.where || !strings.Contains(r.Problem.Message, c.says) {
			t.Errorf("%.60q: %+v, want %s: %s", c.value, r.Problem, c.where, c.says)
		}
	}
}

func TestOtherFindings(t *testing.T) {
	task := sample(t, "shop-front")
	task.Grader = "- {name: service exists, run: kubectl get svc front -n shop -o name}"
	if got := kindsOf(run(t, task)); !strings.HasPrefix(got, "start accepts-wrong") {
		t.Errorf("a grader that passes the start state: %q", got)
	}
	task = sample(t, "shop-front")
	task.Reference = strings.Replace(task.Reference, "8080", "9090", 1)
	if got := kindsOf(run(t, task)); !strings.HasPrefix(got, "reference") {
		t.Errorf("a wrong reference: %q", got)
	}
	task = sample(t, "shop-front")
	task.Reference = task.Start
	task.Reference = task.Reference[strings.LastIndex(task.Reference, "---")+4:]
	task.Start = strings.ReplaceAll(task.Start, "agnhost:2.53", "agnhost")
	if got := kindsOf(run(t, task)); !strings.Contains(got, "moving") {
		t.Errorf("an image without a version: %q", got)
	}
	task = sample(t, "shop-front")
	task.Start = strings.Replace(task.Start, "    spec:\n", "    spec:\n      nodeSelector: {disk: fast}\n", 1)
	if r := run(t, task); len(r.Notes) != 1 || !strings.Contains(r.Notes[0], "nodeSelector") {
		t.Errorf("notes %q", r.Notes)
	}
}

func TestSelectorOfADeploymentCannotChange(t *testing.T) {
	task := sample(t, "report-worker")
	task.Yours = strings.ReplaceAll(task.Reference, "app: worker", "app: other")
	r := run(t, task)
	mine := r.Solutions[len(r.Solutions)-1]
	if len(mine.Refused) != 1 || mine.Right {
		t.Errorf("%+v", mine.Refused)
	}
}

// A typing mistake in a goal must not look like a refused connection.
func TestGoalsMustNameWhatExists(t *testing.T) {
	for _, c := range []struct{ old, new, says string }{
		{"db.data:5432", "db.data", "service.namespace:port"},
		{"db.data:5432", "dbb.data:5432", "no Service dbb"},
		{"to: \"db.data:5432\"}\n- name: the staging", "to: \"db.data:5433\"}\n- name: the staging", "no port 5433"},
	} {
		task := sample(t, "database-access")
		task.Goals = strings.ReplaceAll(task.Goals, c.old, c.new)
		if r := audit.Audit(task); r.Problem == nil || r.Problem.Where != "goals" || !strings.Contains(r.Problem.Message, c.says) {
			t.Errorf("%s: %+v", c.new, r.Problem)
		}
	}
	task := sample(t, "report-worker")
	task.Goals = strings.Replace(task.Goals, "worker/worker: 200Mi", "worker/wroker: 200Mi", 1)
	if r := audit.Audit(task); r.Problem == nil || !strings.Contains(r.Problem.Message, "wroker") {
		t.Errorf("a fact about no container: %+v", r.Problem)
	}
}

// Most images have no /agnhost, so a check that starts it there would fail on a real cluster.
func TestNoConnectionCheckIsOfferedWithoutAClientInTheImage(t *testing.T) {
	task := sample(t, "database-access")
	task.Start = strings.ReplaceAll(task.Start, "registry.k8s.io/e2e-test-images/agnhost:2.53", "nginx:1.27")
	f := run(t, task).Findings[0]
	if f.Kind != "accepts-wrong" || f.Fix != nil || !strings.Contains(f.Detail, "agnhost") {
		t.Errorf("%+v", f)
	}
	task.Grader = "- {name: api connects, run: \"kubectl exec -n shop deploy/api -- /agnhost connect db.data:5432 --timeout=2s\", exit: 0}"
	if r := audit.Audit(task); r.Problem == nil || !strings.Contains(r.Problem.Message, "nginx:1.27") {
		t.Errorf("%+v", r.Problem)
	}
}

func TestChangeToTheNeighbourContainerIsCaught(t *testing.T) {
	task := sample(t, "report-worker")
	task.Grader = run(t, task).Findings[0].Fix.Value
	r := run(t, task)
	if s := solution(t, r, "Gives shipper the resources of worker"); s.Right || !s.Accepted {
		t.Errorf("right %v accepted %v, want a wrong solution that passes", s.Right, s.Accepted)
	}
}

func TestGoalsThatNoSolutionBreaksAreNamed(t *testing.T) {
	if r := run(t, sample(t, "shop-front")); len(r.Untested) != 1 || r.Untested[0] != "the Deployment is untouched" || !strings.Contains(r.Feedback, r.Untested[0]) {
		t.Errorf("untested %q", r.Untested)
	}
	for _, id := range []string{"database-access", "report-worker"} {
		if r := run(t, sample(t, id)); r.Untested == nil || len(r.Untested) != 0 {
			t.Errorf("%s: untested %q", id, r.Untested)
		}
	}
}
