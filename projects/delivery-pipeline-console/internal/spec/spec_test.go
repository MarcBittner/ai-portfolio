package spec

import "testing"

func load(t *testing.T, name string) Pipeline {
	t.Helper()
	p, err := Parse(Samples()[name])
	if err != nil {
		t.Fatal(err)
	}
	return p
}

func TestCriticalPathAndSavings(t *testing.T) {
	p := load(t, "checkout-api")
	if got := Critical(p).Wall; got != 25+380+410+190+70+140+210 {
		t.Fatalf("wall %d", got)
	}
	s := Savings(p, nil)
	if s[0].Step != "build" || s[0].Saves != 270 {
		t.Fatalf("top %+v", s[0])
	}
	for _, x := range s {
		if x.Step == "unit-tests" && x.Saves != 0 {
			t.Fatalf("sharding off the critical path must save nothing: %+v", x)
		}
	}
	all := []string{"build", "security-scan"}
	if got := Critical(Apply(p, all)).Wall; got != 25+110+410+70+140+210 {
		t.Fatalf("fixed wall %d", got)
	}
}

func TestPolicy(t *testing.T) {
	for _, name := range []string{"checkout-api", "cli-release"} {
		if f := Check(load(t, name)); Blocked(f) {
			t.Fatalf("%s blocked: %+v", name, f)
		}
	}
	controls := map[string]bool{}
	for _, f := range Check(load(t, "ledger-worker")) {
		controls[f.Control] = true
	}
	for _, c := range []string{"Change approval", "Build integrity", "Secret handling", "Availability"} {
		if !controls[c] {
			t.Fatalf("missing %s", c)
		}
	}
}

func TestParseRejects(t *testing.T) {
	cycle := "kind: Workflow\nspec:\n  entrypoint: m\n  templates:\n    - name: m\n      dag:\n        tasks:\n          - {name: a, template: c, dependencies: [b]}\n          - {name: b, template: c, dependencies: [a]}\n    - name: c\n      container: {image: \"x:1\"}\n"
	for _, src := range []string{"", "kind: Pod", "::", cycle} {
		if _, err := Parse(src); err == nil {
			t.Fatalf("accepted %q", src)
		}
	}
}
