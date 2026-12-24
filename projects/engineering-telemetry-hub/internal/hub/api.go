package hub

import (
	"context"
	"embed"
	"encoding/csv"
	"encoding/json"
	"errors"
	"io"
	"io/fs"
	"log/slog"
	"math"
	"net/http"
	"strconv"
	"strings"
	"time"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promhttp"
)

//go:embed web
var web embed.FS

const maxBody = 1 << 20

type Server struct {
	store   *Store
	cfg     Config
	now     func() time.Time
	ingests *prometheus.CounterVec
	latency *prometheus.HistogramVec
	drift   prometheus.Gauge
	reg     *prometheus.Registry
}

func NewServer(store *Store, cfg Config) *Server {
	s := &Server{store: store, cfg: cfg, now: time.Now, reg: prometheus.NewRegistry(),
		ingests: prometheus.NewCounterVec(prometheus.CounterOpts{Name: "telemetry_ingest_total", Help: "Test run uploads by outcome."}, []string{"outcome"}),
		latency: prometheus.NewHistogramVec(prometheus.HistogramOpts{Name: "telemetry_http_request_seconds", Help: "Request time by route."}, []string{"route"}),
		drift:   prometheus.NewGauge(prometheus.GaugeOpts{Name: "telemetry_baselines_drifting", Help: "Service baselines currently drifting."}),
	}
	s.reg.MustRegister(s.ingests, s.latency, s.drift)
	return s
}

func (s *Server) Reset(ctx context.Context) error {
	runs, samples := SeedData(s.now())
	return s.store.Reset(ctx, runs, samples)
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	var tooBig *http.MaxBytesError
	switch {
	case errors.As(err, &tooBig):
		reply(w, http.StatusRequestEntityTooLarge, map[string]string{"error": "upload is larger than 1 MB"})
	case errors.Is(err, ErrInvalid):
		reply(w, http.StatusUnprocessableEntity, map[string]string{"error": err.Error()})
	default:
		slog.Error("request failed", "error", err)
		reply(w, http.StatusInternalServerError, map[string]string{"error": "internal error"})
	}
}

// ReadRun accepts JSON, or JUnit XML with the run described in the query string.
func ReadRun(contentType string, query func(string) string, body io.Reader) (Run, error) {
	var run Run
	if strings.Contains(contentType, "json") {
		if err := json.NewDecoder(body).Decode(&run); err != nil {
			var tooBig *http.MaxBytesError
			if errors.As(err, &tooBig) {
				return run, err
			}
			return run, invalid("bad JSON: %v", err)
		}
		return run, nil
	}
	cases, err := ParseJUnit(body)
	if err != nil {
		return run, err
	}
	run = Run{Service: query("service"), Env: query("env"), Release: query("release"),
		Commit: query("commit"), CIRun: query("ci_run"), Attempt: 1, Cases: cases}
	if a := query("attempt"); a != "" {
		if run.Attempt, err = strconv.Atoi(a); err != nil {
			return run, invalid("attempt must be a number")
		}
	}
	return run, nil
}

func (s *Server) ingest(w http.ResponseWriter, r *http.Request) {
	run, err := ReadRun(r.Header.Get("Content-Type"), r.URL.Query().Get, http.MaxBytesReader(w, r.Body, maxBody))
	if err == nil {
		err = run.Validate(s.cfg, s.now())
	}
	if err != nil {
		s.ingests.WithLabelValues("rejected").Inc()
		fail(w, err)
		return
	}
	id, dup, err := s.store.Ingest(r.Context(), run)
	if err != nil {
		fail(w, err)
		return
	}
	if dup {
		s.ingests.WithLabelValues("duplicate").Inc()
		reply(w, http.StatusOK, map[string]any{"duplicate": true, "stored_cases": 0})
		return
	}
	s.ingests.WithLabelValues("stored").Inc()
	reply(w, http.StatusCreated, map[string]any{"run_id": id, "duplicate": false, "stored_cases": len(run.Cases)})
}

func (s *Server) samples(w http.ResponseWriter, r *http.Request) {
	var in []Sample
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&in); err != nil {
		fail(w, invalid("expected a JSON list of samples"))
		return
	}
	if len(in) == 0 || len(in) > 200 {
		fail(w, invalid("send 1 to 200 samples"))
		return
	}
	now := s.now()
	for i := range in {
		p := &in[i]
		_, known := s.cfg.Services[p.Service]
		_, metric := s.cfg.Baseline.Metrics[p.Metric]
		if !known || !metric || !s.cfg.hasEnv(p.Env) || p.Value < 0 || p.Value > math.MaxInt32 {
			fail(w, invalid("sample %d has an unknown service, env or metric, or a value out of range", i+1))
			return
		}
		if p.At.IsZero() || p.At.After(now.Add(time.Hour)) {
			p.At = now.Add(time.Duration(i-len(in)) * time.Millisecond)
		}
	}
	if err := s.store.AddSamples(r.Context(), in); err != nil {
		fail(w, err)
		return
	}
	reply(w, http.StatusCreated, map[string]int{"stored": len(in)})
}

type Overview struct {
	Tests       []TestHealth  `json:"tests"`
	Releases    []ReleaseStat `json:"releases"`
	Regressions []Regression  `json:"regressions"`
	Baselines   []Baseline    `json:"baselines"`
}

func (s *Server) Overview(ctx context.Context) (Overview, error) {
	rows, err := s.store.Results(ctx)
	if err != nil {
		return Overview{}, err
	}
	samples, err := s.store.Samples(ctx)
	if err != nil {
		return Overview{}, err
	}
	o := Overview{Tests(rows, s.cfg), Releases(rows), Regressions(rows, s.cfg), Baselines(samples, s.cfg)}
	n := 0
	for _, b := range o.Baselines {
		if b.State == "drifting" {
			n++
		}
	}
	s.drift.Set(float64(n))
	return o, nil
}

// csvCell stops a spreadsheet from reading an uploaded name as a formula.
func csvCell(v string) string {
	if v != "" && strings.ContainsRune("=+-@\t\r", rune(v[0])) {
		return "'" + v
	}
	return v
}

func (s *Server) Handler() http.Handler {
	mux := http.NewServeMux()
	route := func(pattern string, h http.HandlerFunc) {
		obs := s.latency.WithLabelValues(pattern)
		mux.HandleFunc(pattern, func(w http.ResponseWriter, r *http.Request) {
			start := time.Now()
			h(w, r)
			obs.Observe(time.Since(start).Seconds())
		})
	}
	get := func(pattern string, pick func(Overview) any) {
		route(pattern, func(w http.ResponseWriter, r *http.Request) {
			o, err := s.Overview(r.Context())
			if err != nil {
				fail(w, err)
				return
			}
			reply(w, http.StatusOK, pick(o))
		})
	}
	get("GET /api/v1/overview", func(o Overview) any { return o })
	get("GET /api/v1/tests", func(o Overview) any { return o.Tests })
	get("GET /api/v1/baselines", func(o Overview) any { return o.Baselines })
	route("GET /api/v1/tests.csv", func(w http.ResponseWriter, r *http.Request) {
		o, err := s.Overview(r.Context())
		if err != nil {
			fail(w, err)
			return
		}
		w.Header().Set("Content-Type", "text/csv")
		w.Header().Set("Content-Disposition", `attachment; filename="tests.csv"`)
		w.Header().Set("Cache-Control", "private, no-store")
		out := csv.NewWriter(w)
		_ = out.Write([]string{"service", "suite", "test", "verdict", "pass_rate_pct", "commits", "owner"})
		for _, t := range o.Tests {
			_ = out.Write([]string{t.Service, csvCell(t.Suite), csvCell(t.Name), t.Verdict,
				strconv.FormatFloat(t.PassRate, 'f', 1, 64), strconv.Itoa(t.Commits), t.Team})
		}
		out.Flush()
	})
	route("GET /api/v1/daily", func(w http.ResponseWriter, r *http.Request) {
		d, err := s.store.Daily(r.Context())
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, http.StatusOK, d)
	})
	route("POST /api/v1/runs", s.ingest)
	route("POST /api/v1/samples", s.samples)
	route("POST /api/v1/reset", func(w http.ResponseWriter, r *http.Request) {
		if err := s.Reset(r.Context()); err != nil {
			fail(w, err)
			return
		}
		reply(w, http.StatusOK, map[string]bool{"reset": true})
	})
	route("GET /health", func(w http.ResponseWriter, r *http.Request) {
		if err := s.store.Ping(r.Context()); err != nil {
			reply(w, http.StatusServiceUnavailable, map[string]string{"status": "database unavailable"})
			return
		}
		reply(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.Handle("GET /metrics", promhttp.HandlerFor(s.reg, promhttp.HandlerOpts{}))
	static, _ := fs.Sub(web, "web")
	mux.Handle("GET /", http.FileServer(http.FS(static)))
	return mux
}
