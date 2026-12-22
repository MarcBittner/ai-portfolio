// Package server serves the page and the gate's JSON API.
package server

import (
	"encoding/json"
	"io/fs"
	"net/http"

	assets "blastgate"
	"blastgate/internal/gate"
)

type Change struct {
	ID    string            `json:"id"`
	Title string            `json:"title"`
	Ask   string            `json:"ask"`
	Fix   string            `json:"fix"`
	Files map[string]string `json:"files"`
}

var changes = []Change{
	{ID: "ci-debug", Title: "#318 Let the release job run a smoke test", Fix: "ci-debug-fix",
		Ask: "The release job needs one test token. The author gave it every secret, and permission to edit role policies."},
	{ID: "gcp-analytics", Title: "#321 Let GCP analytics read the feed archive", Fix: "gcp-analytics-fix",
		Ask: "A job on GCP needs files from AWS. The author trusted Google sign-in with no subject, and made the job a project editor."},
	{ID: "eks-debug", Title: "#327 Debug the node cluster from home", Fix: "eks-debug-fix",
		Ask: "An engineer opened the cluster API to the internet and turned off audit logging to cut noise."},
	{ID: "dashboard", Title: "#325 Add an on-call dashboard role",
		Ask: "A read-only role for metrics. This one should merge."},
}

const maxBody = 2 << 20

type request struct {
	Change     string           `json:"change"`
	Plan       json.RawMessage  `json:"plan"`
	Base       json.RawMessage  `json:"base"`
	Exceptions []gate.Exception `json:"exceptions"`
}

func read(name string) []byte {
	b, _ := assets.FS.ReadFile(name)
	return b
}

func known(id string) bool {
	for _, c := range changes {
		if c.ID == id || (c.Fix != "" && c.Fix == id) {
			return true
		}
	}
	return false
}

func files(id string) map[string]string {
	out := map[string]string{}
	entries, _ := fs.ReadDir(assets.FS, "terraform/changes/"+id)
	for _, e := range entries {
		out[e.Name()] = string(read("terraform/changes/" + id + "/" + e.Name()))
	}
	return out
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func New() (http.Handler, error) {
	g, err := gate.New(read("policy/gate.rego"))
	if err != nil {
		return nil, err
	}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/changes", func(w http.ResponseWriter, _ *http.Request) {
		out := make([]Change, len(changes))
		for i, c := range changes {
			c.Files = files(c.ID)
			out[i] = c
		}
		reply(w, 200, out)
	})
	mux.HandleFunc("GET /api/changes/{id}/files", func(w http.ResponseWriter, r *http.Request) {
		id := r.PathValue("id")
		if !known(id) {
			reply(w, 404, map[string]string{"error": "unknown change"})
			return
		}
		reply(w, 200, files(id))
	})
	mux.HandleFunc("GET /api/policy", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		_, _ = w.Write(read("policy/gate.rego"))
	})
	mux.HandleFunc("GET /api/plans/{id}", func(w http.ResponseWriter, r *http.Request) {
		id := r.PathValue("id")
		if id != "base" && !known(id) {
			reply(w, 404, map[string]string{"error": "unknown plan"})
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write(read("plans/" + id + ".json"))
	})
	mux.HandleFunc("POST /api/evaluate", func(w http.ResponseWriter, r *http.Request) {
		var req request
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&req); err != nil {
			reply(w, 400, map[string]string{"error": "the request is not JSON, or is larger than 2 MB"})
			return
		}
		plan, base := []byte(req.Plan), []byte(req.Base)
		if req.Change != "" {
			if !known(req.Change) {
				reply(w, 404, map[string]string{"error": "unknown change"})
				return
			}
			plan, base = read("plans/"+req.Change+".json"), read("plans/base.json")
		}
		res, err := g.Evaluate(r.Context(), plan, base, req.Exceptions)
		if err != nil {
			reply(w, 422, map[string]string{"error": err.Error()})
			return
		}
		reply(w, 200, res)
	})
	web, err := fs.Sub(assets.FS, "web")
	if err != nil {
		return nil, err
	}
	mux.Handle("GET /", http.FileServerFS(web))
	return mux, nil
}
