// Package server is the web page, the JSON API and the admission webhook.
package server

import (
	"embed"
	"encoding/json"
	"io/fs"
	"net/http"
	"strings"

	"accessgate/internal/eval"
	"accessgate/internal/fix"
	"accessgate/internal/jit"
	"accessgate/internal/llm"
	"accessgate/internal/policy"
	"accessgate/internal/samples"
)

//go:embed static
var static embed.FS

const maxBody = 64 << 10

func New(chat llm.Chat) http.Handler {
	desk := jit.NewDesk()
	mux := http.NewServeMux()
	web, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServer(http.FS(web)))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/samples", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, samples.All()) })
	mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, eval.Run()) })
	mux.HandleFunc("POST /api/lint", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Files []policy.File }
		if read(w, r, &in) {
			reply(w, 200, policy.Lint(in.Files))
		}
	})
	mux.HandleFunc("POST /api/fix", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			policy.File
			About string
		}
		if read(w, r, &in) {
			if len(in.About) > 600 {
				in.About = in.About[:600]
			}
			reply(w, 200, fix.Propose(r.Context(), chat, visitor(r), in.About, in.File))
		}
	})
	mux.HandleFunc("POST /admit", func(w http.ResponseWriter, r *http.Request) {
		var in policy.AdmissionReview
		if read(w, r, &in) {
			reply(w, 200, policy.Admit(in))
		}
	})
	mux.HandleFunc("POST /api/jit", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Requester, Text string }
		if !read(w, r, &in) {
			return
		}
		if in.Requester == "" || in.Text == "" || len(in.Text) > 400 || len(in.Requester) > 80 {
			reply(w, 400, map[string]string{"error": "requester and a request of up to 400 characters are required"})
			return
		}
		reply(w, 200, desk.Request(r.Context(), chat, visitor(r), in.Requester, in.Text))
	})
	mux.HandleFunc("POST /api/jit/{id}/{action}", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Actor string }
		if !read(w, r, &in) {
			return
		}
		g, err := desk.Act(r.PathValue("id"), in.Actor, r.PathValue("action"))
		if err != nil {
			reply(w, 409, map[string]any{"error": err.Error(), "grant": g})
			return
		}
		reply(w, 200, map[string]any{"grant": g})
	})
	mux.HandleFunc("GET /api/audit", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, desk.Events()) })
	return mux
}

func visitor(r *http.Request) string {
	ip, _, _ := strings.Cut(r.Header.Get("X-Forwarded-For"), ",")
	if ip == "" {
		ip = r.RemoteAddr
	}
	return ip
}

func read(w http.ResponseWriter, r *http.Request, v any) bool {
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(v); err != nil {
		reply(w, 400, map[string]string{"error": "send JSON under 64 KB"})
		return false
	}
	return true
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}
