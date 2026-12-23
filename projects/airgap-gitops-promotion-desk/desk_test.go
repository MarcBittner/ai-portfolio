package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestBuildOneHidesFourFaults(t *testing.T) {
	r, err := Analyze(Manifests(1), Zarf(1))
	if err != nil {
		t.Fatal(err)
	}
	if len(r.Missing) != 2 || len(r.Unpinned) != 1 || len(r.Internet) != 1 || len(r.Order) != 1 {
		t.Fatalf("unexpected report: %+v", r)
	}
	if !strings.Contains(strings.Join(r.Missing, " "), "change-detector") {
		t.Fatal("the image named only in an operator env var was not found")
	}
}

func TestBuildTwoIsClean(t *testing.T) {
	r, err := Analyze(Manifests(2), Zarf(2))
	if err != nil {
		t.Fatal(err)
	}
	if len(r.Missing)+len(r.Unpinned)+len(r.Internet)+len(r.Order) != 0 {
		t.Fatalf("unexpected report: %+v", r)
	}
}

func TestPromotionPath(t *testing.T) {
	s := Start()
	if _, err := Act(s, "promote", "prod"); err == nil {
		t.Fatal("build 1 must not reach the air-gapped site")
	}
	steps := [][2]string{{"rebuild", "prod"}, {"promote", "dev"}, {"promote", "staging"}, {"keep", "prod"}, {"rolling", "prod"}, {"promote", "prod"}, {"rolling", "bcp"}, {"promote", "bcp"}}
	for _, x := range steps {
		var err error
		if s, err = Act(s, x[0], x[1]); err != nil {
			t.Fatalf("%v: %v", x, err)
		}
	}
	if s.Running["bcp"] != 2 {
		t.Fatalf("state: %+v", s)
	}
}

func TestStagingCannotBeSkipped(t *testing.T) {
	s, _ := Act(Start(), "rebuild", "prod")
	v, err := Evaluate(s, "prod")
	if err != nil || v.Checks[0].Status != "block" {
		t.Fatalf("want a block on the earlier environment: %v %+v", err, v.Checks)
	}
}

func TestAPI(t *testing.T) {
	for _, c := range []struct {
		path, body string
		status     int
	}{
		{"/api/view", `{"env":"prod"}`, 200},
		{"/api/view", `{"env":"moon"}`, 409},
		{"/api/act", `{"env":"prod","action":"promote"}`, 409},
		{"/api/check", `{"manifests":"kind: [","zarf":""}`, 409},
		{"/api/check", `nonsense`, 400},
	} {
		w := httptest.NewRecorder()
		routes().ServeHTTP(w, httptest.NewRequest(http.MethodPost, c.path, strings.NewReader(c.body)))
		if w.Code != c.status {
			t.Errorf("%s %s: got %d, want %d", c.path, c.body, w.Code, c.status)
		}
	}
}
