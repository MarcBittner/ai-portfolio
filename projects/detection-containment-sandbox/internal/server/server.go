// Package server is the web page and its JSON API.
package server

import (
	"crypto/sha256"
	"embed"
	"encoding/hex"
	"encoding/json"
	"io/fs"
	"net/http"
	"strings"

	"containbox/internal/agent"
	"containbox/internal/detect"
	"containbox/internal/eval"
	"containbox/internal/llm"
	"containbox/internal/sandbox"
)

//go:embed static
var static embed.FS

const maxBody = 16 << 10

type caseView struct {
	sandbox.Case
	sandbox.Enrichment
}

type rehearsed struct {
	By   string `json:"by"`
	Note string `json:"note"`
	sandbox.Rehearsal
	Digest string `json:"digest"`
}

// digest ties an approval to the exact plan the analyst saw.
func digest(caseID string, steps []sandbox.Step) string {
	b, _ := json.Marshal([]any{caseID, steps})
	sum := sha256.Sum256(b)
	return hex.EncodeToString(sum[:6])
}

func New(chat llm.Chat) http.Handler {
	mux := http.NewServeMux()
	web, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServer(http.FS(web)))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/cases", func(w http.ResponseWriter, _ *http.Request) {
		var out []caseView
		for _, c := range sandbox.Cases() {
			out = append(out, caseView{c, sandbox.Enrich(c)})
		}
		reply(w, 200, out)
	})
	mux.HandleFunc("GET /api/rules", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]any{"rules": detect.Rules(), "changes": sandbox.Changes})
	})
	mux.HandleFunc("GET /api/source/{file}", func(w http.ResponseWriter, r *http.Request) {
		src, ok := detect.Source(r.PathValue("file"))
		if !ok {
			reply(w, 404, map[string]string{"error": "no such rule file"})
			return
		}
		reply(w, 200, map[string]string{"source": src})
	})
	mux.HandleFunc("POST /api/gate/{change}", func(w http.ResponseWriter, r *http.Request) {
		g, ok := sandbox.Gate(r.PathValue("change"))
		if !ok {
			reply(w, 404, map[string]string{"error": "no such change"})
			return
		}
		reply(w, 200, g)
	})
	mux.HandleFunc("POST /api/plan/{case}/{by}", func(w http.ResponseWriter, r *http.Request) {
		c, ok := sandbox.FindCase(r.PathValue("case"))
		if !ok {
			reply(w, 404, map[string]string{"error": "no such case"})
			return
		}
		var p agent.Plan
		switch r.PathValue("by") {
		case "model":
			p = agent.Propose(r.Context(), chat, visitor(r), c)
		case "playbook":
			p = agent.Plan{By: "playbook", Note: "The response written as Go code.", Steps: sandbox.Playbook(c.ID)}
		case "hijacked":
			p = agent.Plan{By: "hijacked", Note: "Scripted: what an agent would send if it obeyed the note the attacker planted in the request log.", Steps: sandbox.Hijacked(c.ID)}
		default:
			reply(w, 404, map[string]string{"error": "ask for model, playbook or hijacked"})
			return
		}
		reply(w, 200, rehearsed{p.By, p.Note, sandbox.Rehearse(c.ID, p.Steps), digest(c.ID, p.Steps)})
	})
	// Nothing is stored: the plan is rehearsed again here, so an approval cannot smuggle in a refused step.
	mux.HandleFunc("POST /api/approve/{case}", func(w http.ResponseWriter, r *http.Request) {
		c, ok := sandbox.FindCase(r.PathValue("case"))
		if !ok {
			reply(w, 404, map[string]string{"error": "no such case"})
			return
		}
		var in struct {
			Steps  []sandbox.Step `json:"steps"`
			Digest string         `json:"digest"`
		}
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&in); err != nil {
			reply(w, 400, map[string]string{"error": "send JSON under 16 KB"})
			return
		}
		if in.Digest != digest(c.ID, in.Steps) {
			reply(w, 409, map[string]string{"error": "the plan changed after you reviewed it; rehearse it again"})
			return
		}
		got := sandbox.Rehearse(c.ID, in.Steps)
		ran := []string{}
		for _, s := range got.Steps {
			if s.Allowed {
				ran = append(ran, s.Tool+" "+s.Target)
			}
		}
		if len(ran) == 0 {
			reply(w, 409, map[string]string{"error": "every step was refused, so there is nothing to run"})
			return
		}
		reply(w, 200, map[string]any{"ran": ran, "refused": len(got.Steps) - len(ran), "contained": got.Contained, "digest": in.Digest})
	})
	mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, eval.Run()) })
	return mux
}

func visitor(r *http.Request) string {
	ip, _, _ := strings.Cut(r.Header.Get("X-Forwarded-For"), ",")
	if ip == "" {
		ip = r.RemoteAddr
	}
	return ip
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}
