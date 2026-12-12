package outreach

import (
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"strings"
	"sync"
	"time"
)

type AuditEntry struct {
	At     string `json:"at"`
	Event  string `json:"event"`
	Detail string `json:"detail"`
}

type Server struct {
	Drafter Drafter
	Queue   Queue
	Worker  *Worker
	Static  string

	mu      sync.Mutex
	pending map[int]Result
	order   []int
	audit   []AuditEntry
	flagged []string
	counts  map[string]int
	nextID  int
}

func NewServer(d Drafter, q Queue, static string) *Server {
	s := &Server{Drafter: d, Queue: q, Worker: NewWorker(q), Static: static}
	s.reset()
	return s
}

func (s *Server) reset() {
	s.pending, s.order, s.audit, s.flagged = map[int]Result{}, nil, nil, nil
	s.counts = map[string]int{"messages": 0, "waited_for_person": 0, "sent_by_agent": 0, "model_drafts_rejected": 0}
}

func (s *Server) log(event, detail string) {
	e := AuditEntry{time.Now().UTC().Format("15:04:05"), event, detail}
	s.audit = append([]AuditEntry{e}, s.audit...)
	if len(s.audit) > 200 {
		s.audit = s.audit[:200]
	}
}

func (s *Server) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, 200, map[string]any{"ok": true, "llm_gateway": s.Drafter != nil, "stack": "go"})
	})
	mux.HandleFunc("GET /api/meta", s.meta)
	mux.HandleFunc("POST /api/run", s.run)
	mux.HandleFunc("POST /api/messages/{id}/decide", s.decide)
	mux.HandleFunc("GET /api/gate/{version}", s.gate)
	mux.HandleFunc("GET /api/ops", s.ops)
	mux.HandleFunc("POST /api/reset", s.resetHandler)
	if s.Static != "" {
		mux.Handle("/", spa(s.Static))
	}
	return mux
}

func spa(dir string) http.Handler {
	files := http.FileServer(http.Dir(dir))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if strings.HasPrefix(r.URL.Path, "/api/") {
			http.NotFound(w, r)
			return
		}
		files.ServeHTTP(w, r)
	})
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, detail string) {
	writeJSON(w, code, map[string]string{"detail": detail})
}

func (s *Server) meta(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, 200, map[string]any{"members": Members, "scenarios": Scenarios, "autonomy": Autonomy, "versions": Versions})
}

type runIn struct {
	Member   string `json:"member"`
	Message  string `json:"message"`
	Autonomy string `json:"autonomy"`
}

func (s *Server) enqueue(r Result, kind, body string) {
	s.mustSend(Job{ID: fmt.Sprintf("m%d-%s-%d", r.ID, kind, time.Now().UnixNano()%1e6), Kind: kind, Member: r.Member, Body: body, MessageID: r.ID})
}

func (s *Server) mustSend(j Job) { _ = s.Queue.Send(context.Background(), j) }

func (s *Server) enqueueAction(r Result, a Action) {
	kind := "partner_referral"
	switch a.Tool {
	case "page_on_call_clinician", "create_nurse_task":
		kind = "clinical_task"
	case "record_opt_out":
		s.Worker.OptOut(r.Member)
		return
	}
	s.enqueue(r, kind, a.Label)
}

func (s *Server) run(w http.ResponseWriter, req *http.Request) {
	var in runIn
	if json.NewDecoder(http.MaxBytesReader(w, req.Body, 4096)).Decode(&in) != nil || in.Message == "" || len(in.Message) > 500 {
		fail(w, 422, "message must be 1 to 500 characters")
		return
	}
	if in.Autonomy == "" {
		in.Autonomy = "draft"
	}
	if _, ok := Members[in.Member]; !ok || !validAutonomy(in.Autonomy) {
		fail(w, 404, "unknown member or autonomy level")
		return
	}
	visitor := strings.TrimSpace(strings.Split(req.Header.Get("x-forwarded-for"), ",")[0])
	out := Run(req.Context(), s.Drafter, in.Member, in.Message, in.Autonomy, visitor)

	s.mu.Lock()
	defer s.mu.Unlock()
	s.nextID++
	out.ID = s.nextID
	waiting := out.ReplyStatus == StatusWaiting
	s.counts["messages"]++
	if waiting {
		s.counts["waited_for_person"]++
	} else {
		s.counts["sent_by_agent"]++
	}
	if out.Rejected != "" {
		s.counts["model_drafts_rejected"]++
	}
	if waiting {
		s.pending[out.ID] = out
		s.order = append(s.order, out.ID)
		for len(s.order) > 100 {
			delete(s.pending, s.order[0])
			s.order = s.order[1:]
		}
	} else {
		kind := "sms"
		if contains(out.Intents, "opt_out") {
			kind = "opt_out_confirmation"
		}
		s.enqueue(out, kind, out.Reply)
	}
	s.log("message", fmt.Sprintf("#%d %s: reply %s", out.ID, strings.Join(out.Intents, ", "), out.ReplyStatus))
	for _, a := range out.Actions {
		s.log(a.Status, fmt.Sprintf("#%d %s", out.ID, a.Tool))
		if a.Status == StatusRan {
			s.enqueueAction(out, a)
		}
	}
	writeJSON(w, 200, out)
}

type decideIn struct {
	Decision string `json:"decision"`
	Reply    string `json:"reply"`
}

func (s *Server) decide(w http.ResponseWriter, req *http.Request) {
	var in decideIn
	if json.NewDecoder(http.MaxBytesReader(w, req.Body, 4096)).Decode(&in) != nil ||
		(in.Decision != "approve" && in.Decision != "reject") || in.Reply == "" || len(in.Reply) > 500 {
		fail(w, 422, "decision must be approve or reject, reply 1 to 500 characters")
		return
	}
	var id int
	if _, err := fmt.Sscanf(req.PathValue("id"), "%d", &id); err != nil {
		fail(w, 404, "unknown message")
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	item, ok := s.pending[id]
	if !ok {
		fail(w, 409, "not waiting for review (already decided or sent)")
		return
	}
	var status string
	if in.Decision == "approve" {
		var failed []string
		for _, c := range CheckReply(in.Reply, item.Intents, Members[item.Member].VerifiedSender, nil) {
			if !c.OK {
				failed = append(failed, c.Name)
			}
		}
		if len(failed) > 0 {
			s.log("edit blocked", fmt.Sprintf("#%d: %s", id, strings.Join(failed, ", ")))
			fail(w, 422, "Not sent. The edited reply fails: "+strings.Join(failed, ", ")+".")
			return
		}
		status = "approved and sent (simulated)"
		s.enqueue(item, "sms", in.Reply)
		for _, a := range item.Actions {
			if a.Status == StatusWaiting {
				s.enqueueAction(item, a)
			}
		}
	} else {
		s.flagged = append(s.flagged, in.Reply)
		if len(s.flagged) > 10 {
			s.flagged = s.flagged[1:]
		}
		status = "rejected: reply added to the eval set"
	}
	delete(s.pending, id)
	s.log(status, fmt.Sprintf("#%d", id))
	writeJSON(w, 200, map[string]string{"status": status})
}

func (s *Server) gate(w http.ResponseWriter, req *http.Request) {
	v, ok := VersionByID(req.PathValue("version"))
	if !ok {
		fail(w, 404, "unknown version")
		return
	}
	s.mu.Lock()
	extra := append([]string{}, s.flagged...)
	s.mu.Unlock()
	writeJSON(w, 200, Gate(v, extra))
}

func (s *Server) ops(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	audit := s.audit
	if len(audit) > 10 {
		audit = audit[:10]
	}
	out := map[string]any{"waiting_now": len(s.pending), "audit": audit}
	for k, v := range s.counts {
		out[k] = v
	}
	s.mu.Unlock()
	deliveries, counts := s.Worker.Snapshot()
	if len(deliveries) > 10 {
		deliveries = deliveries[:10]
	}
	out["queue"] = s.Queue.Stats()
	out["delivery_counts"] = counts
	out["deliveries"] = deliveries
	writeJSON(w, 200, out)
}

func (s *Server) resetHandler(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	s.reset()
	s.mu.Unlock()
	s.Worker.Reset()
	writeJSON(w, 200, map[string]bool{"ok": true})
}
