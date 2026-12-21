package vrec

import (
	"encoding/json"
	"fmt"
	"io/fs"
	"net/http"
	"strings"
)

type Server struct {
	C   *Cluster
	Web fs.FS
}

func (s *Server) Handler() http.Handler {
	m := http.NewServeMux()
	j := func(w http.ResponseWriter, code int, v any) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(code)
		_ = json.NewEncoder(w).Encode(v)
	}
	bad := func(w http.ResponseWriter, err error) { j(w, 400, map[string]string{"error": err.Error()}) }
	m.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { j(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /api/state", func(w http.ResponseWriter, r *http.Request) {
		j(w, 200, map[string]any{"desired": s.C.Desired(), "backends": s.C.Backends()})
	})
	m.HandleFunc("PUT /api/desired", func(w http.ResponseWriter, r *http.Request) {
		var d Desired
		dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<16))
		dec.DisallowUnknownFields()
		if err := dec.Decode(&d); err != nil {
			bad(w, err)
			return
		}
		s.C.SetDesired(d)
		j(w, 200, s.C.Plan())
	})
	m.HandleFunc("GET /api/plan", func(w http.ResponseWriter, r *http.Request) { j(w, 200, s.C.Plan()) })
	m.HandleFunc("POST /api/apply", func(w http.ResponseWriter, r *http.Request) {
		res, rest := s.C.Apply(r.URL.Query().Get("prune") == "1")
		j(w, 200, map[string]any{"results": res, "remaining": rest})
	})
	m.HandleFunc("POST /api/drift", func(w http.ResponseWriter, r *http.Request) {
		var b struct{ Kind, Volume string }
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<12)).Decode(&b); err != nil {
			bad(w, err)
			return
		}
		if err := s.C.Drift(b.Kind, b.Volume); err != nil {
			bad(w, err)
			return
		}
		j(w, 200, s.C.Plan())
	})
	m.HandleFunc("POST /api/patch", func(w http.ResponseWriter, r *http.Request) {
		var p Patch
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<12)).Decode(&p); err != nil {
			bad(w, err)
			return
		}
		if err := s.C.Patch(p); err != nil {
			bad(w, err)
			return
		}
		j(w, 200, s.C.Plan())
	})
	m.HandleFunc("POST /api/reset", func(w http.ResponseWriter, r *http.Request) { s.C.Reset(); j(w, 200, s.C.Plan()) })
	m.HandleFunc("GET /api/telemetry", func(w http.ResponseWriter, r *http.Request) { j(w, 200, s.C.Telemetry()) })
	m.HandleFunc("GET /api/diagnose", func(w http.ResponseWriter, r *http.Request) { j(w, 200, s.C.Diagnose()) })
	m.HandleFunc("GET /api/eval", func(w http.ResponseWriter, r *http.Request) { j(w, 200, Eval()) })
	m.HandleFunc("GET /metrics", func(w http.ResponseWriter, r *http.Request) {
		t := s.C.Telemetry()
		var b strings.Builder
		fmt.Fprintf(&b, "# TYPE vrec_pending_actions gauge\nvrec_pending_actions %d\n", len(s.C.Plan().Actions))
		b.WriteString("# TYPE vrec_backend_util_p95 gauge\n")
		for _, x := range t.Backends {
			fmt.Fprintf(&b, "vrec_backend_util_p95{backend=%q} %g\n", x.Backend, x.UtilP95)
		}
		b.WriteString("# TYPE vrec_volume_p99_ms gauge\n# TYPE vrec_volume_used_pct gauge\n")
		for _, v := range t.Volumes {
			fmt.Fprintf(&b, "vrec_volume_p99_ms{volume=%q,backend=%q} %g\nvrec_volume_used_pct{volume=%q,backend=%q} %.1f\n", v.Volume, v.Backend, v.P99Ms, v.Volume, v.Backend, v.UsedPct)
		}
		w.Header().Set("Content-Type", "text/plain; version=0.0.4")
		_, _ = w.Write([]byte(b.String()))
	})
	m.Handle("GET /", http.FileServer(http.FS(s.Web)))
	return m
}
