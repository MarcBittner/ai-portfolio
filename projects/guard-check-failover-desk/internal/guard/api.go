package guard

import (
	_ "embed"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"sync"
)

//go:embed ui.html
var ui []byte

// Gateway is the public API in front of a replica pool.
func Gateway(p *Pool) http.Handler {
	var busy sync.Mutex
	mux := http.NewServeMux()
	exclusive := func(w http.ResponseWriter, f func() (any, error)) {
		if !busy.TryLock() {
			writeJSON(w, 409, map[string]string{"error": "a run is in progress, try again in a few seconds"})
			return
		}
		defer busy.Unlock()
		out, err := f()
		switch {
		case errors.Is(err, ErrNotManaged):
			writeJSON(w, 409, map[string]string{"error": err.Error()})
		case err != nil:
			writeJSON(w, 422, map[string]string{"error": err.Error()})
		default:
			writeJSON(w, 200, out)
		}
	}
	decode := func(w http.ResponseWriter, r *http.Request, v any) bool {
		d := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody))
		d.DisallowUnknownFields()
		if err := d.Decode(v); err != nil {
			writeJSON(w, 400, map[string]string{"error": "bad request: " + err.Error()})
			return false
		}
		return true
	}

	mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		_, _ = w.Write(ui)
	})
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /v1/replicas", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]any{"version": p.Version(), "versions": Versions, "replicas": p.Status()})
	})
	mux.HandleFunc("POST /v1/screen", func(w http.ResponseWriter, r *http.Request) {
		var req screenRequest
		if !decode(w, r, &req) {
			return
		}
		if req.Text == "" {
			writeJSON(w, 400, map[string]string{"error": "text is required"})
			return
		}
		writeJSON(w, 200, p.Screen(r.Context(), req.Agent, req.Text, Policy{Protected: true}))
	})
	mux.HandleFunc("POST /v1/traffic", func(w http.ResponseWriter, r *http.Request) {
		var o TrafficOptions
		if !decode(w, r, &o) {
			return
		}
		if o.Requests < 1 || o.Requests > 300 || (o.Fault != "none" && o.Fault != "kill" && o.Fault != "slow") {
			writeJSON(w, 400, map[string]string{"error": "requests must be 1 to 300 and fault one of none, kill, slow"})
			return
		}
		exclusive(w, func() (any, error) { return p.Traffic(r.Context(), o) })
	})
	mux.HandleFunc("POST /v1/rollouts", func(w http.ResponseWriter, r *http.Request) {
		var req struct {
			Version string `json:"version"`
		}
		if !decode(w, r, &req) {
			return
		}
		exclusive(w, func() (any, error) { return p.Rollout(r.Context(), req.Version) })
	})
	mux.HandleFunc("GET /metrics", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/plain; version=0.0.4")
		for _, m := range []struct {
			name string
			v    int64
		}{
			{"guard_requests_total", p.Requests.Load()},
			{"guard_unanswered_total", p.Unanswered.Load()},
			{"guard_hedged_total", p.Hedges.Load()},
			{"guard_blocked_total", p.Blocked.Load()},
		} {
			fmt.Fprintf(w, "# TYPE %s counter\n%s %d\n", m.name, m.name, m.v)
		}
		fmt.Fprintln(w, "# TYPE guard_replica_serving gauge")
		for _, s := range p.Status() {
			up := 0
			if s.State == "serving" {
				up = 1
			}
			fmt.Fprintf(w, "guard_replica_serving{replica=%q,version=%q} %d\n", s.Name, s.Version, up)
		}
	})
	return mux
}
