// Package web serves the desk and its JSON API.
package web

import (
	"embed"
	"encoding/json"
	"io"
	"io/fs"
	"net/http"
	"slices"

	"recoverydesk/internal/estate"
	"recoverydesk/internal/plancheck"
)

//go:embed static
var static embed.FS

type request struct {
	Fixes []string `json:"fixes"`
	Lost  string   `json:"lost"`
}

type view struct {
	Estate   estate.Estate    `json:"estate"`
	Standard []estate.Target  `json:"standard"`
	Findings []estate.Finding `json:"findings"`
	Drill    []estate.Result  `json:"drill"`
}

func evaluate(q request) view {
	base := estate.Sample()
	now := base.With(q.Fixes)
	findings := base.Findings()
	for i := range findings {
		findings[i].Closed = slices.Contains(q.Fixes, findings[i].ID)
	}
	if q.Lost == "" {
		q.Lost = "eastus2"
	}
	return view{Estate: now, Standard: estate.Standard, Findings: findings, Drill: now.Drill(q.Lost)}
}

func reply(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("POST /api/evaluate", func(w http.ResponseWriter, r *http.Request) {
		var q request
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<16)).Decode(&q); err != nil {
			reply(w, http.StatusBadRequest, map[string]string{"error": "bad request"})
			return
		}
		reply(w, http.StatusOK, evaluate(q))
	})
	mux.HandleFunc("POST /api/plan", func(w http.ResponseWriter, r *http.Request) {
		body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 1<<20))
		if err != nil {
			reply(w, http.StatusRequestEntityTooLarge, map[string]string{"error": "plan is larger than 1 MB"})
			return
		}
		rep, err := plancheck.Check(body)
		if err != nil {
			reply(w, http.StatusBadRequest, map[string]string{"error": err.Error()})
			return
		}
		reply(w, http.StatusOK, rep)
	})
	files, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServerFS(files))
	return mux
}
