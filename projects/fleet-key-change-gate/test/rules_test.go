package test

import (
	"path/filepath"
	"testing"
)

func TestAlertRules(t *testing.T) {
	promtool := filepath.Join(programs(t), "promtool")
	if out, code := run(t, promtool, "test", "rules", "rules/alerts_test.yml"); code != 0 {
		t.Fatal(out)
	}
}
