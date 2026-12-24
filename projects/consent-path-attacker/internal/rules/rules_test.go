package rules

import (
	"os"
	"strings"
	"testing"

	"consentpath/internal/openapi"
)

func load(t *testing.T, name string) string {
	t.Helper()
	raw, err := os.ReadFile("../../examples/gatekeep/" + name)
	if err != nil {
		t.Fatal(err)
	}
	return string(raw)
}

func TestMistakesAreReportedWithTheirLine(t *testing.T) {
	d, err := openapi.Parse([]byte(load(t, "api.yaml")))
	if err != nil {
		t.Fatal(err)
	}
	good := load(t, "rules.yaml")
	f, err := Parse([]byte(good), d)
	if err != nil {
		t.Fatal(err)
	}
	kinds := map[string]bool{}
	for _, r := range f.Rules {
		kinds[r.Kind] = true
	}
	if len(f.Rules) != 8 || len(kinds) != 5 {
		t.Errorf("%d rules of %d kinds", len(f.Rules), len(kinds))
	}
	for _, c := range []struct{ old, new, want string }{
		{"kind: once", "kind: twice", `"twice" is not a kind of rule`},
		{"  read: readSession ", "  read: readSesion ", `no call "readSesion"`},
		{"calls: [withdrawConsent, decideConsent]", "calls: [withdrawConsent, decideConcent]", `no call "decideConcent"`},
		{"    event: code.accepted\n", "", `"event" is missing`},
		{"id: withdrawn-is-final", "id: parent-yes-first", "used twice"},
		{"version: 1", "version: 2", "version 2"},
		{"    never: {event: age.passed}\n", "", `either "never" or`},
		{"    kind: final\n", "    kind: final\n   x: 1\n", ""},
	} {
		at := strings.Index(good, c.old)
		if at < 0 {
			t.Fatalf("%q is not in the file", c.old)
		}
		_, err := Parse([]byte(strings.Replace(good, c.old, c.new, 1)), d)
		if err == nil || !strings.HasPrefix(err.Error(), "line ") || !strings.Contains(err.Error(), c.want) {
			t.Errorf("%q: %v", c.new, err)
		}
	}
}

func TestActorsReadSecretsFromTheEnvironmentOnly(t *testing.T) {
	d, err := openapi.Parse([]byte(load(t, "api.yaml")))
	if err != nil {
		t.Fatal(err)
	}
	text := strings.Replace(load(t, "actors.yaml"), "test-signing-game-a", "${SIGNING_KEY}", 1)
	if _, _, err := ParseActors([]byte(text), d); err == nil || !strings.Contains(err.Error(), "SIGNING_KEY is not set") {
		t.Errorf("missing variable: %v", err)
	}
	t.Setenv("SIGNING_KEY", "s3")
	_, secrets, err := ParseActors([]byte(text), d)
	if err != nil {
		t.Fatal(err)
	}
	if got := secrets.Hide("a s3 b"); got != "a ${SIGNING_KEY} b" {
		t.Error(got)
	}
}
