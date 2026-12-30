// Package server is the HTTP face of the gateway.
package server

import (
	"embed"
	"encoding/json"
	"fmt"
	"io"
	"io/fs"
	"log/slog"
	"net/http"
	"time"

	"stream-fallback-desk/internal/gateway"
	"stream-fallback-desk/internal/sse"
)

//go:embed static
var static embed.FS

const maxPaste = 64 << 10

// New serves the page and the API; base is where the made-up providers listen.
func New(base string) http.Handler {
	g := gateway.New(base)
	streams := make(chan struct{}, 24)
	bursts := make(chan struct{}, 2)
	mux := http.NewServeMux()
	files, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServer(http.FS(files)))
	health := func(w http.ResponseWriter, _ *http.Request) { writeJSON(w, 200, map[string]bool{"ok": true}) }
	mux.HandleFunc("GET /healthz", health)
	mux.HandleFunc("GET /health", health)
	mux.HandleFunc("GET /api/catalog", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]any{"providers": gateway.Providers, "faults": gateway.Faults, "prompt": gateway.Prompt})
	})
	mux.HandleFunc("GET /api/stream", func(w http.ResponseWriter, r *http.Request) {
		q := r.URL.Query()
		req := gateway.Request{Primary: q.Get("primary"), Fault: gateway.Fault(q.Get("fault")), Strategy: gateway.Strategy(q.Get("strategy")), Delay: 45 * time.Millisecond}
		if err := req.Validate(); err != nil {
			writeError(w, 400, err.Error())
			return
		}
		if !take(w, streams) {
			return
		}
		defer func() { <-streams }()
		w.Header().Set("Content-Type", "text/event-stream")
		w.Header().Set("Cache-Control", "no-store")
		w.Header().Set("X-Accel-Buffering", "no")
		rc := http.NewResponseController(w)
		res := g.Do(r.Context(), req, nil, func(o gateway.Out) {
			b, _ := json.Marshal(o)
			fmt.Fprintf(w, "data: %s\n\n", b)
			_ = rc.Flush()
		})
		slog.Info("stream", "primary", req.Primary, "fault", req.Fault, "strategy", req.Strategy, "complete", res.Complete, "attempts", len(res.Attempts), "cost_usd", res.CostUSD, "ms", res.TotalMS)
	})
	mux.HandleFunc("POST /api/burst", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Primary, Fault, Strategy string }
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&in); err != nil {
			writeError(w, 400, "body is not JSON")
			return
		}
		req := gateway.Request{Primary: in.Primary, Fault: gateway.Fault(in.Fault), Strategy: gateway.Strategy(in.Strategy), Delay: 5 * time.Millisecond}
		if err := req.Validate(); err != nil {
			writeError(w, 400, err.Error())
			return
		}
		if !take(w, bursts) {
			return
		}
		defer func() { <-bursts }()
		writeJSON(w, 200, map[string]gateway.Burst{
			"without_breaker": g.Run(r.Context(), req, nil),
			"with_breaker":    g.Run(r.Context(), req, gateway.NewBreaker(5, 30*time.Second)),
		})
	})
	mux.HandleFunc("POST /api/inspect", func(w http.ResponseWriter, r *http.Request) {
		b, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxPaste))
		if err != nil {
			writeError(w, 413, "paste at most 64 KB")
			return
		}
		writeJSON(w, 200, sse.Inspect(string(b)))
	})
	return secure(mux)
}

func take(w http.ResponseWriter, slots chan struct{}) bool {
	select {
	case slots <- struct{}{}:
		return true
	default:
		w.Header().Set("Retry-After", "3")
		writeError(w, 429, "busy with other visitors, try again in a few seconds")
		return false
	}
}

func secure(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Referrer-Policy", "no-referrer")
		h.ServeHTTP(w, r)
	})
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func writeError(w http.ResponseWriter, status int, msg string) {
	writeJSON(w, status, map[string]string{"error": msg})
}
