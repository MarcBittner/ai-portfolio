// Package server exposes the masking engine over HTTP and serves the page.
package server

import (
	"embed"
	"encoding/json"
	"io/fs"
	"log"
	"net/http"

	"github.com/MarcBittner/ai-portfolio/projects/shared-phi-log-masking-service/docs"
	"github.com/MarcBittner/ai-portfolio/projects/shared-phi-log-masking-service/internal/mask"
)

//go:embed static
var static embed.FS

const (
	maxBody  = 64 << 10
	maxLines = 200
)

func New(m *mask.Masker) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /v1/teams", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, mask.Teams) })
	mux.HandleFunc("GET /design", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		_, _ = w.Write(docs.Design)
	})
	mux.HandleFunc("POST /v1/mask", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			Team  string   `json:"team"`
			Lines []string `json:"lines"`
		}
		team, ok := decode(w, r, &in, func() (string, int) { return in.Team, len(in.Lines) })
		if !ok {
			return
		}
		lines := make([]string, len(in.Lines))
		counts := map[string]int{}
		for i, l := range in.Lines {
			out, hits := m.Line(l, team.Policy)
			lines[i] = out
			for _, h := range hits {
				counts[h.Kind]++
			}
		}
		// Counts only: this service must never write a caller's line to its own log.
		log.Printf("mask team=%s lines=%d masked=%v", team.ID, len(lines), counts)
		reply(w, 200, map[string]any{"lines": lines, "masked": counts})
	})
	mux.HandleFunc("POST /v1/review", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			Team     string      `json:"team"`
			Proposed mask.Policy `json:"proposed"`
		}
		team, ok := decode(w, r, &in, func() (string, int) { return in.Team, 0 })
		if !ok {
			return
		}
		reply(w, 200, m.Compare(team.Sample, team.Policy, in.Proposed))
	})
	root, err := fs.Sub(static, "static")
	if err != nil {
		panic(err)
	}
	mux.Handle("GET /", http.FileServerFS(root))
	return mux
}

func decode(w http.ResponseWriter, r *http.Request, into any, got func() (string, int)) (mask.Team, bool) {
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(into); err != nil {
		reply(w, 400, map[string]string{"error": "send a JSON body of at most 64 KB"})
		return mask.Team{}, false
	}
	id, n := got()
	team, ok := mask.TeamByID(id)
	switch {
	case !ok:
		reply(w, 404, map[string]string{"error": "unknown team"})
	case n > maxLines:
		reply(w, 400, map[string]string{"error": "at most 200 lines per call"})
		ok = false
	}
	return team, ok
}

func reply(w http.ResponseWriter, status int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body)
}
