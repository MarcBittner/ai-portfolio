// Package web is the page and its API: one change in, one answer out.
package web

import (
	"context"
	"crypto/rand"
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"log"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"

	"cutoffcheck/internal/code"
	"cutoffcheck/internal/devices"
	"cutoffcheck/internal/netmodel"
	"cutoffcheck/internal/pipeline"
)

//go:embed static
var static embed.FS

// The change that waits when the page opens: a route made tidier.
var waiting = Pick{Target: "core_warehouse", Field: "destination", Value: "10.20.16.0/20"}

// safe is the same tidying done right.
var safe = Pick{Target: "core_warehouse", Field: "destination", Value: "10.20.0.0/16"}

const (
	cookie      = "cutoffcheck"
	maxSessions = 40
)

type Pick struct {
	Target string `json:"target"`
	Field  string `json:"field"`
	Value  string `json:"value"`
}

type session struct {
	id, dir string
	used    time.Time
	last    *Result
	pick    Pick
}

type Options struct {
	Network, Work, Mirror, Terraform string
	// Wait is how long a request waits for another visitor's run to end.
	Wait time.Duration
}

type Server struct {
	opt     Options
	tf      pipeline.Terraform
	devices *devices.Service
	url     string
	topo    netmodel.Topology
	// run holds one token: Terraform runs once at a time.
	run chan struct{}

	mu       sync.Mutex
	sessions map[string]*session
	ready    bool
	failed   string
	opening  *Result
	base     []code.Resource
	close    func()
}

func New(opt Options) (*Server, error) {
	if opt.Wait == 0 {
		opt.Wait = 12 * time.Second
	}
	s := &Server{opt: opt, devices: devices.New(), run: make(chan struct{}, 1), sessions: map[string]*session{},
		tf: pipeline.Terraform{Binary: opt.Terraform, Mirror: opt.Mirror, Timeout: 40 * time.Second}}
	raw, err := os.ReadFile(filepath.Join(opt.Network, "topology.json"))
	if err != nil {
		return nil, err
	}
	if err := json.Unmarshal(raw, &s.topo); err != nil {
		return nil, err
	}
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return nil, err
	}
	inner := &http.Server{Handler: s.devices.Handler(), ReadHeaderTimeout: 5 * time.Second}
	go func() { _ = inner.Serve(listener) }()
	s.url = "http://" + listener.Addr().String()
	s.close = func() { _ = inner.Close() }
	return s, nil
}

func (s *Server) Close() { s.close() }

func (s *Server) client(space string) devices.Client {
	return devices.Client{Base: s.url, Space: space}
}

const template = "template"

// Prepare empties the work folder, applies the written network once and answers the
// waiting change once, so that a first visit needs no Terraform run.
func (s *Server) Prepare(ctx context.Context) (err error) {
	defer func() {
		if err != nil {
			s.mu.Lock()
			s.failed = err.Error()
			s.mu.Unlock()
		}
	}()
	if err := os.RemoveAll(s.opt.Work); err != nil {
		return err
	}
	dir := filepath.Join(s.opt.Work, template)
	if err := pipeline.CopyNetwork(s.opt.Network, dir); err != nil {
		return err
	}
	if err := s.tf.Init(ctx, dir); err != nil {
		return err
	}
	plan, err := s.tf.Plan(ctx, dir, s.client(template))
	if err != nil {
		return err
	}
	if err := s.tf.Apply(ctx, dir, s.client(template), plan.Revision, nil); err != nil {
		return err
	}
	base, err := code.Load(dir)
	if err != nil {
		return err
	}
	// The opening answer is a real run on a copy.
	first, err := s.copy("opening")
	if err != nil {
		return err
	}
	opening, err := s.check(ctx, first, base, waiting)
	if err != nil {
		return err
	}
	s.drop(first)
	s.mu.Lock()
	s.base, s.opening, s.ready = base, opening, true
	s.mu.Unlock()
	return nil
}

// copy gives a visitor their own files, state and devices, as after the first apply.
func (s *Server) copy(id string) (*session, error) {
	from := filepath.Join(s.opt.Work, template)
	dir := filepath.Join(s.opt.Work, "visitor-"+id)
	if err := os.MkdirAll(dir, 0o755); err != nil {
		return nil, err
	}
	entries, err := os.ReadDir(from)
	if err != nil {
		return nil, err
	}
	for _, e := range entries {
		name := e.Name()
		if name == ".terraform" {
			if err := os.Symlink(filepath.Join(from, name), filepath.Join(dir, name)); err != nil {
				return nil, err
			}
			continue
		}
		if e.IsDir() || strings.HasPrefix(name, pipeline.PlanFile) {
			continue
		}
		raw, err := os.ReadFile(filepath.Join(from, name))
		if err != nil {
			return nil, err
		}
		if err := os.WriteFile(filepath.Join(dir, name), raw, 0o644); err != nil {
			return nil, err
		}
	}
	s.devices.Clone(template, id)
	return &session{id: id, dir: dir, used: time.Now(), pick: waiting}, nil
}

func (s *Server) drop(v *session) {
	s.devices.Drop(v.id)
	_ = os.RemoveAll(v.dir)
}

func find(resources []code.Resource, label string) (code.Resource, bool) {
	for _, r := range resources {
		if r.Label == label {
			return r, true
		}
	}
	return code.Resource{}, false
}

// check proposes one edit, plans it, compares all traffic and applies it only if nothing
// is lost and no standard is broken.
func (s *Server) check(ctx context.Context, v *session, resources []code.Resource, pick Pick) (*Result, error) {
	r, ok := find(resources, pick.Target)
	if !ok {
		return nil, errors.New("that line is no longer in the code")
	}
	file := filepath.Join(v.dir, r.File)
	original, err := os.ReadFile(file)
	if err != nil {
		return nil, err
	}
	keep := false
	defer func() {
		if !keep {
			if err := os.WriteFile(file, original, 0o644); err != nil {
				log.Print(err)
			}
		}
	}()
	attribute := pick.Field
	if attribute == removeField {
		attribute = ""
	}
	lines, err := code.Edit(v.dir, r, attribute, pick.Value)
	if err != nil {
		return nil, err
	}
	client := s.client(v.id)
	start := time.Now()
	plan, err := s.tf.Plan(ctx, v.dir, client)
	if err != nil {
		return nil, err
	}
	planned := time.Since(start)
	listing, err := client.List(ctx)
	if err != nil {
		return nil, err
	}
	start = time.Now()
	judged, err := pipeline.Judge(s.topo, plan, listing.Objects)
	if err != nil {
		return nil, err
	}
	after, err := netmodel.FromObjects(append(plan.After, pipeline.Unmanaged(plan, listing.Objects)...))
	if err != nil {
		return nil, err
	}
	out, err := answer(s.topo, after, judged)
	if err != nil {
		return nil, err
	}
	out.Seconds = Seconds{Plan: planned.Seconds(), Check: time.Since(start).Seconds()}
	out.Kind, out.Change, out.Lines, out.Plan = "check", describe(s.topo, r), lines, planText(plan.Text)
	switch {
	case len(plan.Changes) == 0:
		out.Verdict, out.Headline = "nochange", "Nothing to change"
		out.Summary = "Terraform's plan is empty: the code already says this."
	case judged.Report.Stopped:
		out.Verdict, out.Headline = "stopped", "Stopped: "+out.Headline
	default:
		start = time.Now()
		if err := s.tf.Apply(ctx, v.dir, client, plan.Revision, nil); err != nil {
			return nil, err
		}
		out.Seconds.Apply = time.Since(start).Seconds()
		keep = true
		out.Verdict, out.Headline = "applied", "Passed and applied: every listed connection still works"
		for _, c := range out.Connections {
			if !c.Works {
				out.Headline = "Applied: it cuts off nothing that worked before"
			}
		}
		out.Summary = "No connection is lost and no written standard is broken, so Terraform applied the change to the devices."
		if out.LostPieces+out.OpenPieces > 0 {
			out.Summary = "Every listed connection and written standard holds, so Terraform applied it. It does change other traffic, listed below."
		}
	}
	return out, nil
}

// hands are the changes somebody can make on a device, past Terraform.
var hands = map[string]struct {
	text string
	make func(s *Server, id string) error
}{
	"rule": {"adds a firewall rule that lets head office staff into the database", func(s *Server, id string) error {
		return s.devices.Put(id, "", netmodel.Object{Kind: netmodel.KindRule, Device: "fw", Name: "quick-fix",
			Body: []byte(`{"device":"fw","name":"quick-fix","position":5,"action":"permit","source":"10.10.10.0/24","destination":"10.30.20.5/32","protocol":"tcp","port":"5432"}`)})
	}},
	"route": {"points the warehouse route on the data center core router at the internet firewall", func(s *Server, id string) error {
		route := netmodel.Route{Device: "core", Name: "warehouse", Destination: "10.20.0.0/19", Metric: 10}
		if o, err := s.devices.Get(id, netmodel.KindRoute, "core", "warehouse"); err == nil {
			if err := json.Unmarshal(o.Body, &route); err != nil {
				return err
			}
		}
		route.NextHop = "edge"
		body, err := json.Marshal(route)
		if err != nil {
			return err
		}
		return s.devices.Put(id, "", netmodel.Object{Kind: netmodel.KindRoute, Device: "core", Name: "warehouse", Body: body})
	}},
}

// hand makes the change on the device, lets the next plan find it and puts it back.
func (s *Server) hand(ctx context.Context, v *session, which string) (*Result, error) {
	h := hands[which]
	if err := h.make(s, v.id); err != nil {
		return nil, err
	}
	client := s.client(v.id)
	start := time.Now()
	plan, err := s.tf.Plan(ctx, v.dir, client)
	if err != nil {
		return nil, err
	}
	planned := time.Since(start)
	listing, err := client.List(ctx)
	if err != nil {
		return nil, err
	}
	start = time.Now()
	judged, err := pipeline.JudgeDrift(s.topo, plan, listing.Objects)
	if err != nil {
		return nil, err
	}
	actual, err := netmodel.FromObjects(listing.Objects)
	if err != nil {
		return nil, err
	}
	out, err := answer(s.topo, actual, judged)
	if err != nil {
		return nil, err
	}
	out.Seconds = Seconds{Plan: planned.Seconds(), Check: time.Since(start).Seconds()}
	effect := "changed the devices"
	switch {
	case judged.Report.Stopped && len(judged.Report.Broken) > 0 && judged.Report.LostPieces == 0:
		effect = "opened what a written standard forbids"
	case judged.Report.Stopped && out.Headline != "":
		effect = "cut a connection: " + out.Headline
	case judged.Report.LostPieces > 0:
		effect = "cut traffic"
	case judged.Report.OpenPieces > 0:
		effect = "opened new traffic"
	}
	out.Headline = "Hand change found and put back. It had " + effect
	out.Kind, out.Verdict, out.Plan = "hand", "restored", planText(plan.Text)
	out.Change = "Somebody " + h.text + "."
	for _, f := range judged.Found {
		thing := "Route"
		if f.Kind == netmodel.KindRule {
			thing = "Firewall rule"
		}
		thing += fmt.Sprintf(" '%s' on the %s", f.Name, strings.ToLower(s.topo.Name(f.Device)))
		if f.How == pipeline.ByRead {
			out.Found = append(out.Found, thing+": found by Terraform's own read of the device, which no longer matches its state.")
		} else {
			out.Found = append(out.Found, thing+": found by comparing the device's full list with Terraform's state. Terraform's plan alone does not see it.")
		}
	}
	start = time.Now()
	if err := s.tf.Apply(ctx, v.dir, client, plan.Revision, pipeline.Remove(judged.Found)); err != nil {
		return nil, err
	}
	out.Seconds.Apply = time.Since(start).Seconds()
	return out, nil
}

// visitor returns the caller's session, if they have one.
func (s *Server) visitor(r *http.Request) *session {
	c, err := r.Cookie(cookie)
	if err != nil {
		return nil
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	v := s.sessions[c.Value]
	if v != nil {
		v.used = time.Now()
	}
	return v
}

// admit finds or makes the caller's session. It is called with the run token held.
func (s *Server) admit(w http.ResponseWriter, r *http.Request) (*session, error) {
	if v := s.visitor(r); v != nil {
		return v, nil
	}
	b := make([]byte, 16)
	if _, err := rand.Read(b); err != nil {
		return nil, err
	}
	v, err := s.copy(hex.EncodeToString(b))
	if err != nil {
		return nil, err
	}
	s.mu.Lock()
	var old *session
	if len(s.sessions) >= maxSessions {
		for _, x := range s.sessions {
			if old == nil || x.used.Before(old.used) {
				old = x
			}
		}
		delete(s.sessions, old.id)
	}
	s.sessions[v.id] = v
	s.mu.Unlock()
	if old != nil {
		s.drop(old)
	}
	http.SetCookie(w, &http.Cookie{Name: cookie, Value: v.id, Path: "/", HttpOnly: true, SameSite: http.SameSiteStrictMode})
	return v, nil
}

type State struct {
	Ready   bool     `json:"ready"`
	Error   string   `json:"error,omitempty"`
	Choices []Target `json:"choices"`
	Pick    Pick     `json:"pick"`
	Safe    Pick     `json:"safe"`
	Hands   []Value  `json:"hands"`
	Result  *Result  `json:"result"`
}

func (s *Server) state(v *session) (State, error) {
	s.mu.Lock()
	st := State{Ready: s.ready, Pick: waiting, Safe: safe, Result: s.opening, Error: s.failed,
		Hands: []Value{{"rule", hands["rule"].text}, {"route", hands["route"].text}}}
	resources := s.base
	if v != nil && v.last != nil {
		st.Result, st.Pick = v.last, v.pick
	}
	s.mu.Unlock()
	if !st.Ready {
		return st, nil
	}
	if v != nil {
		var err error
		if resources, err = code.Load(v.dir); err != nil {
			return st, err
		}
	}
	st.Choices = Choices(s.topo, resources)
	return st, nil
}

func reply(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func refuse(w http.ResponseWriter, status int, message string) {
	reply(w, status, map[string]string{"error": message})
}

// act runs one visitor action with the run token held.
func (s *Server) act(w http.ResponseWriter, r *http.Request, in any, do func(ctx context.Context, w http.ResponseWriter) (int, error)) {
	if !strings.HasPrefix(r.Header.Get("Content-Type"), "application/json") {
		refuse(w, http.StatusUnsupportedMediaType, "Send JSON.")
		return
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 512)).Decode(in); err != nil && !errors.Is(err, io.EOF) {
		refuse(w, http.StatusUnprocessableEntity, "That request could not be read.")
		return
	}
	s.mu.Lock()
	ready := s.ready
	s.mu.Unlock()
	if !ready {
		refuse(w, http.StatusConflict, "The lab is still starting. Try again in a few seconds.")
		return
	}
	select {
	case s.run <- struct{}{}:
	case <-time.After(s.opt.Wait):
		refuse(w, http.StatusConflict, "Another check is running. Try again in a few seconds.")
		return
	case <-r.Context().Done():
		return
	}
	defer func() { <-s.run }()
	// A visitor who leaves must not cut an apply in half.
	ctx, cancel := context.WithTimeout(context.WithoutCancel(r.Context()), 90*time.Second)
	defer cancel()
	if status, err := do(ctx, w); err != nil {
		log.Print(err)
		refuse(w, status, "The run did not finish. Press Reset sample data and try again.")
	}
}

func (s *Server) respond(w http.ResponseWriter, v *session) (int, error) {
	st, err := s.state(v)
	if err != nil {
		return http.StatusUnprocessableEntity, err
	}
	reply(w, http.StatusOK, st)
	return 0, nil
}

func (s *Server) Handler() http.Handler {
	mux := http.NewServeMux()
	files, err := fs.Sub(static, "static")
	if err != nil {
		panic(err)
	}
	mux.Handle("GET /", http.FileServerFS(files))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		s.mu.Lock()
		ready, failed := s.ready, s.failed
		s.mu.Unlock()
		if failed != "" {
			reply(w, http.StatusInternalServerError, map[string]string{"status": "failed"})
			return
		}
		reply(w, http.StatusOK, map[string]any{"status": "ok", "ready": ready})
	})
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, r *http.Request) {
		if status, err := s.respond(w, s.visitor(r)); err != nil {
			log.Print(err)
			refuse(w, status, "The page could not be built.")
		}
	})
	mux.HandleFunc("POST /api/check", func(w http.ResponseWriter, r *http.Request) {
		var pick Pick
		s.act(w, r, &pick, func(ctx context.Context, w http.ResponseWriter) (int, error) {
			// The picks are checked before anything is made for this visitor.
			v := s.visitor(r)
			st, err := s.state(v)
			if err != nil {
				return http.StatusUnprocessableEntity, err
			}
			if !allowed(st.Choices, pick.Target, pick.Field, pick.Value) {
				refuse(w, http.StatusUnprocessableEntity, "Pick each part of the change from its list.")
				return 0, nil
			}
			if v, err = s.admit(w, r); err != nil {
				return http.StatusUnprocessableEntity, err
			}
			resources, err := code.Load(v.dir)
			if err != nil {
				return http.StatusUnprocessableEntity, err
			}
			out, err := s.check(ctx, v, resources, pick)
			if err != nil {
				return http.StatusFailedDependency, err
			}
			s.mu.Lock()
			v.last, v.pick = out, pick
			s.mu.Unlock()
			return s.respond(w, v)
		})
	})
	mux.HandleFunc("POST /api/hand", func(w http.ResponseWriter, r *http.Request) {
		var in struct {
			Which string `json:"which"`
		}
		s.act(w, r, &in, func(ctx context.Context, w http.ResponseWriter) (int, error) {
			if _, ok := hands[in.Which]; !ok {
				refuse(w, http.StatusUnprocessableEntity, "Pick what the hand does from the list.")
				return 0, nil
			}
			v, err := s.admit(w, r)
			if err != nil {
				return http.StatusUnprocessableEntity, err
			}
			out, err := s.hand(ctx, v, in.Which)
			if err != nil {
				return http.StatusFailedDependency, err
			}
			s.mu.Lock()
			v.last = out
			s.mu.Unlock()
			return s.respond(w, v)
		})
	})
	mux.HandleFunc("POST /api/reset", func(w http.ResponseWriter, r *http.Request) {
		var in struct{}
		s.act(w, r, &in, func(_ context.Context, w http.ResponseWriter) (int, error) {
			if v := s.visitor(r); v != nil {
				s.mu.Lock()
				delete(s.sessions, v.id)
				s.mu.Unlock()
				s.drop(v)
			}
			http.SetCookie(w, &http.Cookie{Name: cookie, Path: "/", MaxAge: -1, HttpOnly: true, SameSite: http.SameSiteStrictMode})
			return s.respond(w, nil)
		})
	})
	return secure(mux)
}

func secure(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Security-Policy", "default-src 'self'; img-src data:; frame-ancestors 'none'")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Referrer-Policy", "no-referrer")
		next.ServeHTTP(w, r)
	})
}
