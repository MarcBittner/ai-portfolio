// Package web serves the page: the review tool, and beside it the lab controls.
package web

import (
	"bytes"
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"net/http"
	"net/http/httputil"
	"net/url"
	"path"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/prometheus/client_golang/prometheus/promhttp"

	assets "github.com/MarcBittner/ai-portfolio/projects/cache-readiness"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/checks"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/lab"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/metrics"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/plan"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/sizing"
	"github.com/MarcBittner/ai-portfolio/projects/cache-readiness/internal/snapshot"
)

const (
	maxUpload   = 4 << 20
	planDir     = "infra/plans"
	nodeTimeout = int(lab.NodeTimeout / time.Millisecond)
)

type Server struct {
	Lab           *lab.Lab
	PrometheusURL string
	GrafanaURL    string
	// WakeGrafana returns once Grafana answers; it runs only while it is used.
	WakeGrafana func(context.Context) error

	reviewMu sync.Mutex
	queue    chan struct{}
	uploads  chan struct{}

	mu     sync.Mutex
	latest *reviewResponse
	frozen *foolResult
}

type PlanCase struct {
	Name string `json:"name"`
	Note string `json:"note"`
}

// The note for each folder under infra/plans; drift is judged from the state file.
var planNotes = map[string]string{
	"safe-add-replica":    "Adds a second replica to each shard. In place.",
	"replace-kms-key":     "Sets a customer KMS key. It reads like a small security change.",
	"risky-settings":      "Turns failover off, lowers reserved memory, changes the eviction policy.",
	"scale-out-add-shard": "Goes from 3 shards to 4.",
	"drift":               "The state file, not a change: it declares 4 shards with 2 replicas.",
}

func planCases() []PlanCase {
	var out []PlanCase
	entries, _ := assets.Files.ReadDir(planDir)
	for _, e := range entries {
		if e.IsDir() {
			out = append(out, PlanCase{Name: e.Name(), Note: planNotes[e.Name()]})
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Name < out[j].Name })
	return out
}

func loadCase(name string) (*plan.Declared, []byte, error) {
	for _, c := range planCases() {
		if c.Name == name {
			file := "plan.json"
			if name == "drift" {
				file = "state.json"
			}
			b, err := assets.Files.ReadFile(path.Join(planDir, name, file))
			if err != nil {
				return nil, nil, err
			}
			d, err := plan.Read(bytes.NewReader(b))
			return d, b, err
		}
	}
	return nil, nil, fmt.Errorf("no sample plan %q", name)
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, err error) {
	reply(w, code, map[string]string{"error": err.Error()})
}

func visitor(w http.ResponseWriter, r *http.Request) string {
	if c, err := r.Cookie("visitor"); err == nil && len(c.Value) == 4 {
		if _, err := hex.DecodeString(c.Value); err == nil {
			return "visitor " + c.Value
		}
	}
	b := make([]byte, 2)
	rand.Read(b)
	v := hex.EncodeToString(b)
	http.SetCookie(w, &http.Cookie{Name: "visitor", Value: v, Path: "/", MaxAge: 86400, SameSite: http.SameSiteLaxMode, HttpOnly: true})
	return "visitor " + v
}

var errBusyReviews = errors.New("many reviews are waiting, try again in a moment")

// turn lets one visitor's review run at a time and bounds how many wait.
func (s *Server) turn() (func(), error) {
	select {
	case s.queue <- struct{}{}:
	default:
		return nil, errBusyReviews
	}
	s.reviewMu.Lock()
	return func() { s.reviewMu.Unlock(); <-s.queue }, nil
}

// Collect reads the lab cluster exactly as the CLI reads any cluster.
func (s *Server) Collect(ctx context.Context) (*snapshot.Snapshot, error) {
	var err error
	for _, p := range s.Lab.Cluster.Base() {
		if !s.Lab.Cluster.Alive(p) {
			continue
		}
		var snap *snapshot.Snapshot
		snap, err = snapshot.Collect(ctx, snapshot.Options{Addr: lab.Addr(p), User: "cachecheck", Password: s.Lab.Cluster.ReadPass})
		if err == nil {
			return snap, nil
		}
	}
	if err == nil {
		err = errors.New("no node of the lab cluster is up")
	}
	return nil, err
}

func (s *Server) liveMetrics(ctx context.Context) (*metrics.Series, error) {
	if s.PrometheusURL == "" {
		return nil, errors.New("no Prometheus")
	}
	return metrics.Prometheus(ctx, s.PrometheusURL, lab.MetricsWindow)
}

type reviewRequest struct {
	Peak       float64            `json:"peak"`
	Plan       string             `json:"plan"`
	Thresholds *checks.Thresholds `json:"thresholds"`
}

type reviewResponse struct {
	Report   checks.Report      `json:"report"`
	Snapshot *snapshot.Snapshot `json:"snapshot,omitempty"`
	Plan     *plan.Declared     `json:"plan,omitempty"`
	Notes    []string           `json:"notes,omitempty"`
	// At is when the review began: a change after it is not in the report.
	At    int64  `json:"at,omitempty"`
	AgeMS int64  `json:"age_ms"`
	By    string `json:"by,omitempty"`
	run   int
}

func clampPeak(p float64) float64 {
	if !(p > 0) {
		return 1.5
	}
	return min(max(p, 1), 10)
}

func (s *Server) review(ctx context.Context, q reviewRequest) (*reviewResponse, error) {
	done, err := s.turn()
	if err != nil {
		return nil, err
	}
	defer done()
	ctx, cancel := context.WithTimeout(ctx, 20*time.Second)
	defer cancel()
	out := &reviewResponse{At: time.Now().UnixMilli()}
	snap, err := s.Collect(ctx)
	if err != nil {
		return nil, err
	}
	in := checks.Input{Snap: snap, Peak: clampPeak(q.Peak), NodeTimeoutMS: nodeTimeout, Now: time.Now()}
	if q.Thresholds != nil {
		if err := q.Thresholds.Validate(); err != nil {
			return nil, err
		}
		in.T = *q.Thresholds
	}
	if m, err := s.liveMetrics(ctx); err == nil {
		in.Metrics = m
	} else {
		out.Notes = append(out.Notes, "metrics not used: "+err.Error())
	}
	if q.Plan != "" {
		d, _, err := loadCase(q.Plan)
		if err != nil {
			return nil, err
		}
		in.Plan, out.Plan = d, d
	}
	out.Report, out.Snapshot = checks.Review(in), snap
	if run := s.Lab.State(1 << 62).Run; run != nil && run.State == "running" && run.Kind != "freeze" {
		out.Notes = append(out.Notes, "read while \""+run.Title+"\" was running on the cluster")
	}
	return out, nil
}

func formFile(r *http.Request, name string) (io.ReadCloser, bool) {
	f, h, err := r.FormFile(name)
	if err != nil || h.Size == 0 {
		return nil, false
	}
	return f, true
}

// upload reviews files in memory. The body limit is below the in-memory limit of
// the multipart parser, so nothing is written to disk.
func (s *Server) upload(w http.ResponseWriter, r *http.Request) {
	select {
	case s.uploads <- struct{}{}:
		defer func() { <-s.uploads }()
	default:
		fail(w, http.StatusTooManyRequests, errors.New("too many uploads at once, try again in a moment"))
		return
	}
	r.Body = http.MaxBytesReader(w, r.Body, maxUpload)
	if err := r.ParseMultipartForm(maxUpload + 1<<20); err != nil {
		fail(w, http.StatusRequestEntityTooLarge, fmt.Errorf("upload is over %d MiB or not a form", maxUpload>>20))
		return
	}
	peak, _ := strconv.ParseFloat(r.FormValue("peak"), 64)
	timeout, _ := strconv.Atoi(r.FormValue("node_timeout_ms"))
	cores, _ := strconv.Atoi(r.FormValue("node_cores"))
	in := checks.Input{Peak: clampPeak(peak), NodeTimeoutMS: timeout, NodeCores: cores, Now: time.Now()}
	out := &reviewResponse{}
	if f, ok := formFile(r, "snapshot"); ok {
		snap, err := snapshot.Read(f)
		if err != nil {
			fail(w, http.StatusBadRequest, err)
			return
		}
		in.Snap, out.Snapshot, in.Now = snap, snap, snap.TakenAt
	}
	if f, ok := formFile(r, "plan"); ok {
		d, err := plan.Read(f)
		if err != nil {
			fail(w, http.StatusBadRequest, fmt.Errorf("plan file: %w", err))
			return
		}
		in.Plan, out.Plan = d, d
	}
	if f, ok := formFile(r, "metrics"); ok {
		m, err := metrics.ReadCSV(f)
		if err != nil {
			fail(w, http.StatusBadRequest, err)
			return
		}
		in.Metrics = m
	}
	if in.Snap == nil && in.Plan == nil && in.Metrics == nil {
		fail(w, http.StatusBadRequest, errors.New("choose at least one file"))
		return
	}
	out.Report = checks.Review(in)
	reply(w, http.StatusOK, out)
}

func (s *Server) meta() map[string]any {
	return map[string]any{
		"plans":              planCases(),
		"thresholds":         checks.Defaults(),
		"read_only":          lab.ReadOnlyRules,
		"sizing":             sizing.Default(),
		"nodes":              sizing.Nodes,
		"clients":            []lab.ClientSettings{lab.Plain, lab.Tuned},
		"prometheus_queries": metrics.Queries,
	}
}

func sizingInput(q url.Values) sizing.Input {
	in := sizing.Default()
	for k, p := range map[string]*float64{"peak_rps": &in.PeakRPS, "commands_per_request": &in.CmdsPerReq, "long_lived_records": &in.Records,
		"bytes_per_record": &in.RecordBytes, "short_lived_keys": &in.ShortKeys, "bytes_per_short_key": &in.ShortBytes,
		"growth_percent_per_month": &in.GrowthMonthly, "months": &in.Months, "reserved_memory_percent": &in.ReservedPct,
		"max_fill_percent": &in.Headroom, "ops_per_second_per_shard": &in.ShardOps} {
		if v, err := strconv.ParseFloat(q.Get(k), 64); err == nil {
			*p = v
		}
	}
	for k, p := range map[string]*int{"replicas_per_shard": &in.Replicas, "zones": &in.Zones} {
		if v, err := strconv.Atoi(q.Get(k)); err == nil {
			*p = v
		}
	}
	if v := q.Get("node_type"); v != "" {
		in.NodeType = v
	}
	return in
}

// hidden are the Grafana paths that would show Prometheus or Grafana internals.
var hidden = regexp.MustCompile(`^/grafana/(metrics($|/)|api/datasources/(proxy/|(uid/)?[^/]+/(resources|health)))`)

// grafana is read-only: GET, plus the one POST dashboards use to run queries.
func (s *Server) grafana() http.Handler {
	target, err := url.Parse(s.GrafanaURL)
	if err != nil || s.GrafanaURL == "" {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			fail(w, http.StatusConflict, errors.New("Grafana is not running here"))
		})
	}
	p := &httputil.ReverseProxy{Rewrite: func(pr *httputil.ProxyRequest) {
		pr.SetURL(target)
		pr.Out.Host = pr.In.Host
		pr.Out.Header.Del("Authorization")
		pr.Out.Header.Del("Cookie")
	}, ModifyResponse: func(res *http.Response) error { res.Header.Del("Set-Cookie"); return nil },
		ErrorHandler: func(w http.ResponseWriter, r *http.Request, err error) {
			fail(w, http.StatusFailedDependency, errors.New("Grafana is starting"))
		}}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		clean := path.Clean(r.URL.Path)
		allowed := r.Method == http.MethodGet || r.Method == http.MethodHead || r.Method == http.MethodPost && clean == "/grafana/api/ds/query"
		if !allowed || strings.HasPrefix(clean, "/grafana/login") || strings.HasPrefix(clean, "/grafana/api/admin") || strings.HasPrefix(clean, "/grafana/api/live") || hidden.MatchString(clean) {
			fail(w, http.StatusForbidden, errors.New("the public dashboard is read-only"))
			return
		}
		if q := r.URL.Query(); q.Has("editPanel") {
			q.Del("editPanel")
			http.Redirect(w, r, (&url.URL{Path: clean, RawQuery: q.Encode()}).String(), http.StatusFound)
			return
		}
		if r.Method == http.MethodPost {
			r.Body = http.MaxBytesReader(w, r.Body, 64<<10)
		}
		if s.WakeGrafana != nil {
			if err := s.WakeGrafana(r.Context()); err != nil {
				fail(w, http.StatusConflict, err)
				return
			}
		}
		p.ServeHTTP(w, r)
	})
}

func (s *Server) alerts(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 3*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, "GET", s.PrometheusURL+"/api/v1/rules?type=alert", nil)
	if err != nil || s.PrometheusURL == "" {
		fail(w, http.StatusConflict, errors.New("Prometheus is not running here"))
		return
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		fail(w, http.StatusFailedDependency, errors.New("Prometheus is starting"))
		return
	}
	defer res.Body.Close()
	w.Header().Set("Content-Type", "application/json")
	io.Copy(w, io.LimitReader(res.Body, 1<<20))
}

func (s *Server) Handler() http.Handler {
	s.uploads = make(chan struct{}, 3)
	s.queue = make(chan struct{}, 8)
	s.Lab.OnFrozen = s.reviewFrozen
	mux := http.NewServeMux()
	static, _ := fs.Sub(assets.Files, "web")
	files := http.FileServerFS(static)
	mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
		visitor(w, r)
		w.Header().Set("Cache-Control", "no-cache")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:")
		files.ServeHTTP(w, r)
	})
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		up := 0
		for _, p := range s.Lab.Cluster.Base() {
			if s.Lab.Cluster.Alive(p) {
				up++
			}
		}
		code := http.StatusOK
		if up < 3 {
			code = http.StatusServiceUnavailable
		}
		reply(w, code, map[string]any{"redis_nodes_up": up})
	})
	mux.HandleFunc("GET /api/meta", func(w http.ResponseWriter, r *http.Request) { reply(w, 200, s.meta()) })
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, r *http.Request) {
		me := visitor(w, r)
		if r.URL.Query().Get("watch") == "1" {
			s.Lab.Watch()
		}
		since, _ := strconv.ParseInt(r.URL.Query().Get("since"), 10, 64)
		reply(w, 200, struct {
			lab.State
			You string `json:"you"`
		}{s.Lab.State(since), me})
	})
	mux.HandleFunc("POST /api/review", func(w http.ResponseWriter, r *http.Request) {
		var q reviewRequest
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 8<<10)).Decode(&q); err != nil && err != io.EOF {
			fail(w, 400, errors.New("bad request body"))
			return
		}
		s.Lab.Watch()
		out, err := s.review(r.Context(), q)
		if err != nil {
			fail(w, http.StatusFailedDependency, err)
			return
		}
		out.By = visitor(w, r)
		if q.Plan == "" && q.Thresholds == nil && len(out.Notes) == 0 {
			s.keep(out)
		}
		reply(w, 200, out)
	})
	mux.HandleFunc("GET /api/review/latest", s.latestReview)
	mux.HandleFunc("POST /api/fool/{case}", s.fool)
	mux.HandleFunc("GET /api/fool/freeze", func(w http.ResponseWriter, _ *http.Request) {
		s.mu.Lock()
		defer s.mu.Unlock()
		reply(w, 200, map[string]any{"result": s.frozen})
	})
	mux.HandleFunc("POST /api/review/upload", s.upload)
	mux.HandleFunc("GET /api/report.md", func(w http.ResponseWriter, r *http.Request) {
		peak, _ := strconv.ParseFloat(r.URL.Query().Get("peak"), 64)
		out, err := s.review(r.Context(), reviewRequest{Peak: peak, Plan: r.URL.Query().Get("plan")})
		if err != nil {
			fail(w, http.StatusFailedDependency, err)
			return
		}
		w.Header().Set("Content-Type", "text/markdown; charset=utf-8")
		w.Header().Set("Content-Disposition", `attachment; filename="cache-review.md"`)
		out.Report.WriteMarkdown(w)
	})
	mux.HandleFunc("GET /api/snapshot.json", func(w http.ResponseWriter, r *http.Request) {
		done, err := s.turn()
		if err != nil {
			fail(w, http.StatusTooManyRequests, err)
			return
		}
		defer done()
		snap, err := s.Collect(r.Context())
		if err != nil {
			fail(w, http.StatusFailedDependency, err)
			return
		}
		w.Header().Set("Content-Disposition", `attachment; filename="snapshot.json"`)
		reply(w, 200, snap)
	})
	mux.HandleFunc("GET /api/plan/{name}", func(w http.ResponseWriter, r *http.Request) {
		d, raw, err := loadCase(r.PathValue("name"))
		if err != nil {
			fail(w, 404, err)
			return
		}
		if r.URL.Query().Get("raw") == "1" {
			w.Header().Set("Content-Type", "application/json")
			w.Header().Set("Content-Disposition", `attachment; filename="`+r.PathValue("name")+`.json"`)
			w.Write(raw)
			return
		}
		rep := checks.Review(checks.Input{Plan: d})
		reply(w, 200, reviewResponse{Report: rep, Plan: d})
	})
	mux.HandleFunc("POST /api/action/{kind}", func(w http.ResponseWriter, r *http.Request) {
		me := visitor(w, r)
		s.Lab.Watch()
		run, err := s.Lab.Do(r.PathValue("kind"), me)
		switch {
		case errors.Is(err, lab.ErrBusy):
			reply(w, http.StatusConflict, map[string]any{"error": fmt.Sprintf("%s is running %q. Watch it, or wait.", run.By, run.Title), "run": run})
		case err != nil:
			fail(w, 404, err)
		default:
			reply(w, 202, map[string]any{"run": run})
		}
	})
	mux.HandleFunc("POST /api/stop", func(w http.ResponseWriter, r *http.Request) {
		if !s.Lab.Stop(visitor(w, r), false) {
			fail(w, http.StatusConflict, errors.New("nothing of yours to stop"))
			return
		}
		reply(w, 200, map[string]bool{"stopping": true})
	})
	mux.HandleFunc("GET /api/last/{kind}", func(w http.ResponseWriter, r *http.Request) {
		reply(w, 200, map[string]any{"run": s.Lab.Last(r.PathValue("kind"))})
	})
	mux.HandleFunc("POST /api/trace", func(w http.ResponseWriter, r *http.Request) {
		s.Lab.Watch()
		t, err := s.Lab.TraceOne(r.Context())
		if err != nil {
			fail(w, http.StatusFailedDependency, err)
			return
		}
		reply(w, 200, t)
	})
	mux.HandleFunc("GET /api/alerts", s.alerts)
	mux.HandleFunc("GET /api/sizing", func(w http.ResponseWriter, r *http.Request) {
		in := sizingInput(r.URL.Query())
		res, err := sizing.Compute(in)
		if err != nil {
			fail(w, 400, err)
			return
		}
		reply(w, 200, map[string]any{"input": in, "result": res, "node_source": sizing.NodeSource})
	})
	mux.Handle("GET /metrics", promhttp.HandlerFor(s.Lab.Reg, promhttp.HandlerOpts{}))
	g := s.grafana()
	mux.Handle("GET /grafana/", g)
	mux.Handle("POST /grafana/", g)
	return mux
}
