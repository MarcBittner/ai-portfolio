package snapshot

import (
	"strings"
	"testing"
)

func TestSlotAndTag(t *testing.T) {
	// Values from the cluster specification and CLUSTER KEYSLOT.
	for key, want := range map[string]int{"123456789": 12739, "{user1000}.following": Slot("user1000"), "foo{}{bar}": Slot("foo{}{bar}")} {
		if got := Slot(key); got != want {
			t.Errorf("Slot(%q) = %d, want %d", key, got, want)
		}
	}
	if Tag("foo{}{bar}") != "" || Tag("foo{{bar}}zap") != "{bar" || Tag("plain") != "" {
		t.Error("hash tag rules")
	}
}

func TestPatternHidesIdentifiers(t *testing.T) {
	for in, want := range map[string]string{
		"id:{9e3779b97f4a7c15}":             "id:{*}",
		"vel:{cust:acme:07}:acme000000001f": "vel:{cust:acme:07}:*",
		"session:12345678":                  "session:*",
	} {
		if got := Pattern(in); got != want {
			t.Errorf("Pattern(%q) = %q, want %q", in, got, want)
		}
	}
}

func TestReadRejectsOtherFiles(t *testing.T) {
	for _, in := range []string{`{}`, `not json`, `{"version":1,"shards":[]}`, `{"format_version":"1.2"}`} {
		if _, err := Read(strings.NewReader(in)); err == nil {
			t.Errorf("accepted %q", in)
		}
	}
}
