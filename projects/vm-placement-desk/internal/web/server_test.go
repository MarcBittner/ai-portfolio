package web

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"vmplacementdesk/internal/migrate"
)

func call(h http.Handler, method, path, body string) (int, string) {
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	return w.Code, w.Body.String()
}

func TestAPI(t *testing.T) {
	release := make(chan struct{})
	h := (&Server{Migrate: func(context.Context, *migrate.Run) { <-release }}).Handler()
	defer close(release)
	mig := `{"busy_mb":4,"bandwidth_mbps":64,"downtime_ms":300,"deadline_s":10,"fault":""}`
	for _, c := range []struct {
		method, path, body string
		code               int
		has                string
	}{
		{"GET", "/health", "", 200, "ok"},
		{"GET", "/", "", 200, "<title>"},
		{"GET", "/api/fleet", "", 200, "host-01"},
		{"GET", "/api/compare", "", 200, "balance"},
		{"POST", "/api/place", `{"vcpu":4,"mem_gb":8,"cpu_level":2,"policy":"pack"}`, 200, "domain_xml"},
		{"POST", "/api/place", `{"vcpu":0,"mem_gb":8,"policy":"pack"}`, 422, "vCPU"},
		{"POST", "/api/place", `{`, 400, "bad request"},
		{"POST", "/api/drain", `{"host":"host-01","policy":"balance","parallel":2,"link_gbit":25}`, 200, "waves"},
		{"POST", "/api/drain", `{"host":"nope","policy":"pack","parallel":2,"link_gbit":25}`, 422, "unknown host"},
		{"POST", "/api/migrations", `{"busy_mb":999}`, 422, "busy_mb"},
		{"POST", "/api/migrations", mig, 202, "mig-"},
		{"POST", "/api/migrations", mig, 409, "already running"},
		{"GET", "/api/migrations/none", "", 404, "no such"},
	} {
		code, body := call(h, c.method, c.path, c.body)
		if code != c.code || !strings.Contains(body, c.has) {
			t.Errorf("%s %s: %d %s", c.method, c.path, code, body)
		}
	}
}
