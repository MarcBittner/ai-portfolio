package main

import (
	"embed"
	"encoding/json"
	"io/fs"
	"log"
	"net/http"
	"strings"
)

//go:embed web
var web embed.FS

type server struct {
	store *Store
	chat  chatFunc
}

type docView struct {
	Doc
	Status string `json:"status"` // empty while the document still counts
}

type fieldView struct {
	Field
	Answer
	Verified string `json:"verified,omitempty"`
	Reviewed bool   `json:"reviewed"`
}

type household struct {
	ID     string      `json:"id"`
	Name   string      `json:"name"`
	Docs   []docView   `json:"docs"`
	Fields []fieldView `json:"fields"`
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	code, msg := status(err), err.Error()
	if code == 500 {
		log.Print(err)
		msg = "Something went wrong. Try Reset sample data."
	}
	reply(w, code, map[string]string{"error": msg})
}

func (s *server) state(w http.ResponseWriter, r *http.Request) {
	cases, err := s.store.Cases(r.Context())
	if err != nil {
		fail(w, err)
		return
	}
	production, x, err := s.store.Shipped(r.Context())
	if err != nil {
		fail(w, err)
		return
	}
	verified := map[string]Case{}
	for _, c := range cases {
		verified[c.Trust+"/"+c.Field] = c
	}
	var households []household
	for _, t := range trusts {
		h := household{ID: t.ID, Name: t.Name}
		gone := dead(t, ruleOps(t))
		for _, d := range t.Docs {
			h.Docs = append(h.Docs, docView{d, gone[d.ID]})
		}
		for _, f := range t.Fields {
			c := verified[t.ID+"/"+f.Key]
			v := fieldView{f, x.Answers[t.ID+"/"+f.Key], c.Expected, c.Source == "reviewer"}
			if v.Reviewed {
				v.Value, v.Review = c.Expected, false
			}
			h.Fields = append(h.Fields, v)
		}
		households = append(households, h)
	}
	reply(w, 200, map[string]any{"production": production, "pipelines": pipelines, "households": households,
		"suiteSize": len(cases), "readBy": x.ReadBy, "model": s.chat != nil})
}

func body(w http.ResponseWriter, r *http.Request, v any) bool {
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(v) != nil {
		fail(w, refuse(400, "The request was not readable."))
		return false
	}
	return true
}

func (s *server) run(w http.ResponseWriter, r *http.Request) {
	var in struct{ Pipeline string }
	if !body(w, r, &in) {
		return
	}
	if in.Pipeline != latestMention && in.Pipeline != applyOps && in.Pipeline != reviewGuard {
		fail(w, refuse(422, "Unknown version."))
		return
	}
	cases, err := s.store.Cases(r.Context())
	if err != nil {
		fail(w, err)
		return
	}
	base, current, err := s.store.Shipped(r.Context())
	if err != nil {
		fail(w, err)
		return
	}
	x := extract(r.Context(), in.Pipeline, s.chat)
	if err := s.store.SaveRun(r.Context(), in.Pipeline, Run{base, len(cases), x}); err != nil {
		fail(w, err)
		return
	}
	reply(w, 200, map[string]any{"pipeline": in.Pipeline, "base": base, "readBy": x.ReadBy, "rejected": x.Rejected,
		"report": score(cases, current.Answers, x.Answers)})
}

func (s *server) ship(w http.ResponseWriter, r *http.Request) {
	var in struct{ Pipeline string }
	if !body(w, r, &in) {
		return
	}
	if err := s.store.Ship(r.Context(), in.Pipeline); err != nil {
		fail(w, err)
		return
	}
	reply(w, 200, map[string]string{"production": in.Pipeline})
}

func (s *server) review(w http.ResponseWriter, r *http.Request) {
	var in struct{ Trust, Field, Value, Para string }
	if !body(w, r, &in) {
		return
	}
	added, err := s.store.Verify(r.Context(), in.Trust, in.Field, in.Value, in.Para)
	if err != nil {
		fail(w, err)
		return
	}
	reply(w, 200, map[string]any{"saved": in.Value, "added": added})
}

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		if err := s.store.db.Ping(r.Context()); err != nil {
			reply(w, 503, map[string]string{"status": "database unavailable"})
			return
		}
		reply(w, 200, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/state", s.state)
	mux.HandleFunc("POST /api/runs", s.run)
	mux.HandleFunc("POST /api/ship", s.ship)
	mux.HandleFunc("POST /api/reviews", s.review)
	mux.HandleFunc("POST /api/reset", func(w http.ResponseWriter, r *http.Request) {
		if err := s.store.Reset(r.Context()); err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, map[string]string{"status": "reset"})
	})
	static, _ := fs.Sub(web, "web")
	files := http.FileServerFS(static)
	mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
		// A mistyped address leads back to the demo, not to a bare "404 page not found".
		if _, err := fs.Stat(static, strings.TrimPrefix(r.URL.Path, "/")); err != nil && r.URL.Path != "/" {
			http.Redirect(w, r, "/", http.StatusSeeOther)
			return
		}
		files.ServeHTTP(w, r)
	})
	return mux
}
