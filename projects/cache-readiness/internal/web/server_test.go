package web

import (
	"bytes"
	"encoding/json"
	"mime/multipart"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"

	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/lab"
)

func server(t *testing.T) http.Handler {
	t.Helper()
	grafana := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("grafana")) }))
	t.Cleanup(grafana.Close)
	return (&Server{Lab: lab.New(lab.Config{Dir: t.TempDir()}), GrafanaURL: grafana.URL}).Handler()
}

func upload(t *testing.T, h http.Handler, field string, content []byte) *httptest.ResponseRecorder {
	t.Helper()
	var b bytes.Buffer
	m := multipart.NewWriter(&b)
	f, _ := m.CreateFormFile(field, "x.json")
	f.Write(content)
	m.Close()
	req := httptest.NewRequest("POST", "/api/review/upload", &b)
	req.Header.Set("Content-Type", m.FormDataContentType())
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	return rec
}

func TestUpload(t *testing.T) {
	h := server(t)
	good, err := os.ReadFile("../../infra/plans/replace-kms-key/plan.json")
	if err != nil {
		t.Fatal(err)
	}
	rec := upload(t, h, "plan", good)
	var out reviewResponse
	if json.Unmarshal(rec.Body.Bytes(), &out); rec.Code != 200 || out.Report.Overall != "Not ready" {
		t.Fatal(rec.Code, rec.Body.String())
	}
	for name, c := range map[string]struct {
		field string
		body  []byte
		code  int
	}{
		"not json":       {"plan", []byte("hello"), 400},
		"not a snapshot": {"snapshot", []byte("{}"), 400},
		"too large":      {"plan", bytes.Repeat([]byte("a"), maxUpload+1), 413},
		"no file":        {"other", []byte("x"), 400},
	} {
		if got := upload(t, h, c.field, c.body); got.Code != c.code {
			t.Errorf("%s: %d %s", name, got.Code, got.Body.String())
		}
	}
}

func TestGrafanaIsReadOnly(t *testing.T) {
	h := server(t)
	for req, want := range map[string]int{
		"GET /grafana/d/cache": 200, "GET /grafana/d/cache?editPanel=1": 302, "GET /grafana/metrics": 403,
		"GET /grafana/api/datasources/proxy/uid/prometheus/api/v1/status/config": 403, "GET /grafana/api/datasources/uid/prometheus/resources/api/v1/status/flags": 403, "POST /grafana/api/ds/query": 200, "GET /grafana/login": 403, "POST /grafana/login": 403,
		"POST /grafana/api/dashboards/db": 403, "GET /grafana/api/admin/settings": 403, "DELETE /grafana/api/dashboards/uid/cache": 405,
	} {
		method, path, _ := strings.Cut(req, " ")
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(method, path, strings.NewReader("{}")))
		if rec.Code != want {
			t.Errorf("%s = %d, want %d", req, rec.Code, want)
		}
	}
}

func TestReviewQueueIsBounded(t *testing.T) {
	s := &Server{queue: make(chan struct{}, 1)}
	done, err := s.turn()
	if err != nil {
		t.Fatal(err)
	}
	if _, err := s.turn(); err != errBusyReviews {
		t.Fatalf("a full queue must refuse: %v", err)
	}
	done()
	if done, err = s.turn(); err != nil {
		t.Fatal(err)
	}
	done()
}

// The proxy in front of the app replaces 502, 503 and 504 with its own page.
func TestAnotherSystemDownIsNotAGatewayError(t *testing.T) {
	h := (&Server{Lab: lab.New(lab.Config{Dir: t.TempDir()}), GrafanaURL: "http://127.0.0.1:1", PrometheusURL: "http://127.0.0.1:1"}).Handler()
	for req, want := range map[string]int{"GET /api/alerts": 424, "GET /grafana/d/cache": 424, "GET /api/snapshot.json": 424, "GET /api/report.md": 424} {
		method, path, _ := strings.Cut(req, " ")
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(method, path, nil))
		if rec.Code != want {
			t.Errorf("%s = %d, want %d: %s", req, rec.Code, want, rec.Body)
		}
	}
}

func TestSamplePlansLoad(t *testing.T) {
	cases := planCases()
	if len(cases) != 5 {
		t.Fatal(cases)
	}
	for _, c := range cases {
		if _, _, err := loadCase(c.Name); err != nil || c.Note == "" {
			t.Error(c.Name, err)
		}
	}
}
