package server

import (
	"context"
	"crypto/rand"
	"embed"
	"encoding/hex"
	"errors"
	"fmt"
	"html/template"
	"io/fs"
	"net"
	"net/http"
	"strconv"
	"strings"
	"time"

	"inboxagent/internal/agent"
	"inboxagent/internal/flow"
	"inboxagent/internal/llm"
)

//go:embed templates/*.html
var tmplFS embed.FS

type Server struct {
	store  *flow.Store
	llm    *llm.Client
	tmpl   *template.Template
	static fs.FS
	mux    *http.ServeMux
}

func New(store *flow.Store, c *llm.Client, static fs.FS) *Server {
	s := &Server{store: store, llm: c, static: static, mux: http.NewServeMux()}
	s.tmpl = template.Must(template.New("").Funcs(template.FuncMap{
		"pct": func(f float64) string { return fmt.Sprintf("%.0f%%", f*100) },
	}).ParseFS(tmplFS, "templates/*.html"))
	s.mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("ok")) })
	s.mux.HandleFunc("GET /{$}", s.index)
	s.mux.HandleFunc("GET /mail/{id}", s.mail)
	s.mux.HandleFunc("POST /triage/{id}", s.triage)
	s.mux.HandleFunc("POST /approve/{id}", s.approve)
	s.mux.HandleFunc("POST /resume/{run}", s.resume)
	s.mux.HandleFunc("POST /reset", s.reset)
	s.mux.HandleFunc("GET /effects", s.effects)
	s.mux.HandleFunc("GET /eval", s.eval)
	s.mux.Handle("GET /static/", http.StripPrefix("/static/", http.FileServerFS(static)))
	return s
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) { s.mux.ServeHTTP(w, r) }

func (s *Server) sid(w http.ResponseWriter, r *http.Request) string {
	if c, err := r.Cookie("sid"); err == nil && len(c.Value) == 16 {
		return c.Value
	}
	b := make([]byte, 8)
	rand.Read(b)
	v := hex.EncodeToString(b)
	http.SetCookie(w, &http.Cookie{Name: "sid", Value: v, Path: "/", HttpOnly: true, SameSite: http.SameSiteLaxMode})
	return v
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("X-Forwarded-For"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	h, _, _ := net.SplitHostPort(r.RemoteAddr)
	return h
}

func (s *Server) render(w http.ResponseWriter, name string, data any) {
	w.Header().Set("content-type", "text/html; charset=utf-8")
	if err := s.tmpl.ExecuteTemplate(w, name, data); err != nil {
		http.Error(w, err.Error(), 500)
	}
}

type EffectsView struct {
	Contacts, Slack, Issues, Holds, Drafts, Other []flow.Effect
	Total                                         int
}

func (s *Server) effectsView(sid string) EffectsView {
	var v EffectsView
	for _, e := range s.store.Effects(sid) {
		v.Total++
		switch {
		case strings.HasPrefix(e.Tool, "crm."):
			v.Contacts = append(v.Contacts, e)
		case e.Tool == "slack.post":
			v.Slack = append(v.Slack, e)
		case e.Tool == "github.create_issue":
			v.Issues = append(v.Issues, e)
		case e.Tool == "calendar.hold":
			v.Holds = append(v.Holds, e)
		case e.Tool == "email.save_draft":
			v.Drafts = append(v.Drafts, e)
		default:
			v.Other = append(v.Other, e)
		}
	}
	return v
}

func (s *Server) index(w http.ResponseWriter, r *http.Request) {
	sid := s.sid(w, r)
	s.render(w, "index.html", map[string]any{"Mails": agent.DemoMails(), "Effects": s.effectsView(sid), "Eval": agent.Eval()})
}

func (s *Server) mail(w http.ResponseWriter, r *http.Request) {
	m, ok := agent.Find(r.PathValue("id"))
	if !ok || !m.Demo {
		http.NotFound(w, r)
		return
	}
	s.render(w, "mail.html", m)
}

type planView struct {
	Mail    agent.Mail
	Intent  string
	Why     []string
	Steps   []agent.Step
	Draft   agent.Draft
	Visible bool
}

func (s *Server) triage(w http.ResponseWriter, r *http.Request) {
	m, ok := agent.Find(r.PathValue("id"))
	if !ok || !m.Demo {
		http.NotFound(w, r)
		return
	}
	intent, why := agent.Classify(m)
	ctx, cancel := context.WithTimeout(r.Context(), 45*time.Second)
	defer cancel()
	d := agent.MakeDraft(ctx, s.llm, m, intent, visitor(r))
	steps := agent.Plan(m, intent, d.Text)
	s.render(w, "plan.html", planView{Mail: m, Intent: intent, Why: why, Steps: steps, Draft: d, Visible: d.Text != ""})
}

func (s *Server) approve(w http.ResponseWriter, r *http.Request) {
	sid := s.sid(w, r)
	m, ok := agent.Find(r.PathValue("id"))
	if !ok || !m.Demo {
		http.NotFound(w, r)
		return
	}
	r.ParseForm()
	intent, _ := agent.Classify(m)
	draft := r.FormValue("draft")
	if draft != "" && agent.ValidateDraft(draft) != "" {
		http.Error(w, "draft rejected: "+agent.ValidateDraft(draft), 400)
		return
	}
	steps := agent.Plan(m, intent, draft)
	crashAt := -1
	if r.FormValue("crash") == "1" {
		for i, st := range steps {
			if st.Blocked == "" {
				crashAt = i
				break
			}
		}
	}
	id, err := s.store.Create(sid, m, intent, steps, crashAt, time.Now().Unix())
	if err != nil {
		http.Error(w, err.Error(), 500)
		return
	}
	s.runView(w, sid, id)
}

func (s *Server) runView(w http.ResponseWriter, sid string, id int64) {
	err := s.store.Execute(sid, id)
	run, gerr := s.store.Get(sid, id)
	if gerr != nil {
		http.Error(w, gerr.Error(), 404)
		return
	}
	s.render(w, "run.html", map[string]any{"Run": run, "Crashed": errors.Is(err, flow.ErrCrash), "Effects": s.effectsView(sid)})
}

func (s *Server) resume(w http.ResponseWriter, r *http.Request) {
	sid := s.sid(w, r)
	id, _ := strconv.ParseInt(r.PathValue("run"), 10, 64)
	s.runView(w, sid, id)
}

func (s *Server) reset(w http.ResponseWriter, r *http.Request) {
	s.store.Reset(s.sid(w, r))
	w.Header().Set("HX-Refresh", "true")
}

func (s *Server) effects(w http.ResponseWriter, r *http.Request) {
	s.render(w, "effects.html", s.effectsView(s.sid(w, r)))
}

func (s *Server) eval(w http.ResponseWriter, r *http.Request) {
	s.render(w, "eval.html", agent.Eval())
}
