package main

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"log/slog"
	"net/http"
	"os"
	"sort"
	"sync"
	"time"
)

//go:embed static/index.html
var page []byte

var buckets = []float64{0.001, 0.005, 0.01, 0.05, 0.1, 0.5, 1}

type metrics struct {
	sync.Mutex
	count map[string]int
	sum   map[string]float64
	le    map[string][]int
}

func newMetrics() *metrics {
	return &metrics{count: map[string]int{}, sum: map[string]float64{}, le: map[string][]int{}}
}

func (m *metrics) observe(route string, code int, d float64) {
	m.Lock()
	defer m.Unlock()
	k := fmt.Sprintf("route=%q,code=\"%d\"", route, code)
	m.count[k]++
	m.sum[k] += d
	if m.le[k] == nil {
		m.le[k] = make([]int, len(buckets))
	}
	for i, b := range buckets {
		if d <= b {
			m.le[k][i]++
		}
	}
}

func (m *metrics) write(w http.ResponseWriter) {
	m.Lock()
	defer m.Unlock()
	w.Header().Set("Content-Type", "text/plain; version=0.0.4")
	keys := make([]string, 0, len(m.count))
	for k := range m.count {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	fmt.Fprintln(w, "# TYPE http_request_duration_seconds histogram")
	for _, k := range keys {
		for i, b := range buckets {
			fmt.Fprintf(w, "http_request_duration_seconds_bucket{%s,le=\"%g\"} %d\n", k, b, m.le[k][i])
		}
		fmt.Fprintf(w, "http_request_duration_seconds_bucket{%s,le=\"+Inf\"} %d\n", k, m.count[k])
		fmt.Fprintf(w, "http_request_duration_seconds_sum{%s} %g\n", k, m.sum[k])
		fmt.Fprintf(w, "http_request_duration_seconds_count{%s} %d\n", k, m.count[k])
	}
}

type recorder struct {
	http.ResponseWriter
	code int
}

func (r *recorder) WriteHeader(c int) { r.code = c; r.ResponseWriter.WriteHeader(c) }

type result struct {
	Parts   []Part `json:"parts"`
	Steps   []Step `json:"steps"`
	After   Inputs `json:"after"`
	Summary string `json:"summary"`
	Alerts  string `json:"alerts"`
}

func evaluate(in Inputs) result {
	parts := Analyze(in)
	steps, after := Plan(in)
	if steps == nil {
		steps = []Step{}
	}
	return result{parts, steps, after, Summary(in, parts, steps), Alerts(after)}
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func analyze(w http.ResponseWriter, r *http.Request) {
	var in Inputs
	d := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096))
	d.DisallowUnknownFields()
	if err := d.Decode(&in); err != nil {
		writeJSON(w, 400, FieldError{"body", "must be JSON with the listed number fields, under 4 kB"})
		return
	}
	if e := Validate(in); e != nil {
		writeJSON(w, 400, e)
		return
	}
	writeJSON(w, 200, evaluate(in))
}

func newHandler() http.Handler {
	m := newMetrics()
	log := slog.New(slog.NewJSONHandler(os.Stdout, nil))
	mux := http.NewServeMux()
	mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		w.Header().Set("Cache-Control", "no-cache")
		_, _ = w.Write(page)
	})
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { writeJSON(w, 200, map[string]bool{"ok": true}) })
	mux.HandleFunc("GET /metrics", func(w http.ResponseWriter, _ *http.Request) { m.write(w) })
	mux.HandleFunc("POST /api/analyze", analyze)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		rec := &recorder{w, 200}
		w.Header().Set("X-Content-Type-Options", "nosniff")
		mux.ServeHTTP(rec, r)
		route := "other"
		switch r.URL.Path {
		case "/", "/health", "/metrics", "/api/analyze":
			route = r.URL.Path
		}
		d := time.Since(start).Seconds()
		m.observe(route, rec.code, d)
		if route != "/health" {
			log.Info("request", "route", route, "code", rec.code, "ms", d*1000)
		}
	})
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	s := &http.Server{Addr: ":" + port, Handler: newHandler(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second, WriteTimeout: 10 * time.Second, IdleTimeout: 60 * time.Second}
	if err := s.ListenAndServe(); err != nil {
		slog.Error("server stopped", "error", err.Error())
		os.Exit(1)
	}
}
