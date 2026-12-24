package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestPortFromTheEnvironment(t *testing.T) {
	t.Setenv("PORT", "")
	if got := defaultListen(); got != ":8080" {
		t.Errorf("no PORT: %s", got)
	}
	t.Setenv("PORT", "9000")
	if got := defaultListen(); got != ":9000" {
		t.Errorf("PORT=9000: %s", got)
	}
}

// Prometheus scrapes the page's own port, so its file has to follow PORT.
func TestPrometheusFollowsThePort(t *testing.T) {
	path, err := prometheusConfig("../../deploy", t.TempDir(), "0.0.0.0:9000")
	if err != nil {
		t.Fatal(err)
	}
	b, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(b), "127.0.0.1:9000") || strings.Contains(string(b), "127.0.0.1:8080") {
		t.Errorf("%s", b)
	}
	if _, err := os.Stat(filepath.Join(filepath.Dir(path), "rules.yml")); err != nil {
		t.Error(err)
	}
}
