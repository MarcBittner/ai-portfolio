// Package server is the HTTP face of the preflight: JSON endpoints and one static page.
package server

import (
	"context"
	"embed"
	"encoding/json"
	"errors"
	"fmt"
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
	"say what to fix first and why. Use only the facts given. Do not add numbers, risks or consequences that are not in the facts."

var numbers = regexp.MustCompile(`\d+(?:\.\d+)*`)

// risks are the claims a small model likes to add to an upgrade note; each must already be in the facts.
var risks = regexp.MustCompile(`(?i)leak|breach|attack|expos|compromis|vulnerab|malicious|corrupt|data loss`)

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
	for _, w := range risks.FindAllString(reply, -1) {
		if !strings.Contains(strings.ToLower(facts), strings.ToLower(w)) {
			return false
		}
	}
	return true
}

// facts returns what the model may use, the steps every note opens with, and the note to show without a model.
func facts(r preflight.Report) (all, before, template string) {
	var first, known, unknown []string
	for _, f := range r.Before {
		first = append(first, strings.TrimSuffix(f.Action, ".")+" ("+f.Title+").")
	}
	for _, c := range r.Causes {
		line := c.Component + ": " + c.Title + ". Next step: " + c.Action
		if c.Code == "" {
			unknown = append(unknown, line)
		} else {
			known = append(known, line)
		}
	}
	all = "Status: " + r.Status + "."
	if len(first) > 0 {
		before = "Before you start: " + strings.Join(first, " ") + " "
		all += " " + strings.TrimSpace(before)
	}
	if len(known) > 0 {
		all += " Root causes: " + strings.Join(known, " | ")
	}
	if len(unknown) > 0 {
		all += " Unexplained failures: " + strings.Join(unknown, " | ")
	}
	if lines := append(known, unknown...); len(lines) > 0 {
		return all, before, "Start with " + lines[0]
	}
	return all + " No workload is failing.", before, "No workload is failing. Preflight status: " + r.Status + "."
}

type Note struct {
	Text  string `json:"text"`
	Tier  string `json:"tier"`
	Label string `json:"label"`
}

func note(ctx context.Context, chat llm.Chat, visitor string, r preflight.Report) Note {
	f, before, template := facts(r)
	if len(r.Causes) == 0 && len(r.Before) == 0 {
		return Note{template, "offline", "nothing is failing, so there was nothing to ask"}
	}
	reply, err := chat(ctx, visitor, system, f, 90)
	if err != nil {
		return Note{before + template, "offline", err.Error()}
	}
	if !grounded(reply.Text, f) {
		return Note{before + template, "offline", "the model's reply said something the facts do not"}
	}
	return Note{before + strings.TrimSpace(reply.Text), reply.Tier, reply.Label}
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

// badBody answers a request that could not be read.
func badBody(w http.ResponseWriter, err error) {
	var big *http.MaxBytesError
	if errors.As(err, &big) {
		send(w, http.StatusUnprocessableEntity, map[string]string{"error": fmt.Sprintf("The text is too long. The limit is %d bytes.", preflight.MaxValues)})
		return
	}
	send(w, http.StatusBadRequest, map[string]string{"error": "The request could not be read. Reload the page."})
}

func report(w http.ResponseWriter, q *http.Request) (preflight.Report, bool) {
	var body request
	if err := json.NewDecoder(http.MaxBytesReader(w, q.Body, 64<<10)).Decode(&body); err != nil {
		badBody(w, err)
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
			badBody(w, err)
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
