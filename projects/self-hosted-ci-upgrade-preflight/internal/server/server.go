// Package server is the HTTP face of the preflight: JSON endpoints and one static page.
package server

import (
	"context"
	"embed"
	"encoding/json"
	"io/fs"
	"net/http"
	"regexp"
	"strings"

	"ciupgrade/internal/llm"
	"ciupgrade/internal/preflight"
)

//go:embed static
var static embed.FS

const system = "You write for the operator of a self-hosted CI server whose upgrade failed. In at most three short sentences, " +
	"say what to fix first and why. Use only the facts given. Do not add numbers that are not in the facts."

var numbers = regexp.MustCompile(`\d+`)

func grounded(reply, facts string) bool {
	if strings.TrimSpace(reply) == "" || len(reply) > 600 {
		return false
	}
	have := map[string]bool{}
	for _, n := range numbers.FindAllString(facts, -1) {
		have[n] = true
	}
	for _, n := range numbers.FindAllString(reply, -1) {
		if !have[n] {
			return false
		}
	}
	return true
}

func facts(r preflight.Report) (string, string) {
	if len(r.Causes) == 0 {
		return "Status: " + r.Status + ". No workload is failing.", "No workload is failing. Preflight status: " + r.Status + "."
	}
	var lines []string
	for _, c := range r.Causes {
		lines = append(lines, c.Component+": "+c.Title+". Next step: "+c.Action)
	}
	return "Status: " + r.Status + ". Root causes: " + strings.Join(lines, " | "), "Start with " + lines[0]
}

type Note struct {
	Text  string `json:"text"`
	Tier  string `json:"tier"`
	Label string `json:"label"`
}

func note(ctx context.Context, chat llm.Chat, visitor string, r preflight.Report) Note {
	f, template := facts(r)
	reply, err := chat(ctx, visitor, system, f, 90)
	if err != nil {
		return Note{template, "offline", "built-in answer: " + err.Error()}
	}
	if !grounded(reply.Text, f) {
		return Note{template, "offline", "built-in answer: the model reply stated something outside the computed facts"}
	}
	return Note{strings.TrimSpace(reply.Text), reply.Tier, reply.Label}
}

func send(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

type request struct {
	Install string  `json:"install"`
	Values  *string `json:"values"`
}

func report(w http.ResponseWriter, q *http.Request) (preflight.Report, bool) {
	var body request
	if err := json.NewDecoder(http.MaxBytesReader(w, q.Body, 64<<10)).Decode(&body); err != nil {
		send(w, http.StatusBadRequest, map[string]string{"error": "bad request"})
		return preflight.Report{}, false
	}
	in, ok := preflight.Find(body.Install)
	if !ok {
		send(w, http.StatusNotFound, map[string]string{"error": "unknown install"})
		return preflight.Report{}, false
	}
	values := in.Values
	if body.Values != nil {
		values = *body.Values
	}
	r, err := preflight.Run(in, values)
	if err != nil {
		send(w, http.StatusUnprocessableEntity, map[string]string{"error": err.Error()})
		return preflight.Report{}, false
	}
	return r, true
}

func New(chat llm.Chat) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { send(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/installs", func(w http.ResponseWriter, _ *http.Request) {
		send(w, 200, map[string]any{"installs": preflight.Samples(), "target": preflight.Target.Version,
			"service": preflight.SampleService, "fixedService": preflight.FixedService})
	})
	mux.HandleFunc("POST /api/run", func(w http.ResponseWriter, q *http.Request) {
		if r, ok := report(w, q); ok {
			send(w, 200, r)
		}
	})
	mux.HandleFunc("POST /api/note", func(w http.ResponseWriter, q *http.Request) {
		if r, ok := report(w, q); ok {
			visitor, _, _ := strings.Cut(q.Header.Get("x-forwarded-for"), ",")
			send(w, 200, note(q.Context(), chat, visitor, r))
		}
	})
	mux.HandleFunc("POST /api/gate", func(w http.ResponseWriter, q *http.Request) {
		var body struct {
			Manifest string `json:"manifest"`
		}
		if err := json.NewDecoder(http.MaxBytesReader(w, q.Body, 64<<10)).Decode(&body); err != nil {
			send(w, 400, map[string]string{"error": "bad request"})
			return
		}
		g, err := preflight.ReleaseGate(body.Manifest)
		if err != nil {
			send(w, 422, map[string]string{"error": err.Error()})
			return
		}
		send(w, 200, g)
	})
	mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { send(w, 200, preflight.Evaluate(preflight.Cases())) })
	files, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServerFS(files))
	return mux
}
