package rpipe

import (
	"encoding/json"
	"fmt"
	"io/fs"
	"net/http"
	"strings"
	"sync"
	"time"
)

const maxBatch = 5000

type Server struct {
	mu      sync.Mutex
	P       *Pipeline
	Web     fs.FS
	lastRun time.Time
	last    struct {
		N    int     `json:"events"`
		Rate float64 `json:"events_per_second"`
	}
}

func NewServer(web fs.FS) *Server { return &Server{P: New(Clock), Web: web} }

func (s *Server) pipe() *Pipeline {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.P
}

func (s *Server) Handler() http.Handler {
	m := http.NewServeMux()
	j := func(w http.ResponseWriter, code int, v any) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(code)
		_ = json.NewEncoder(w).Encode(v)
	}
	m.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { j(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /api/state", func(w http.ResponseWriter, r *http.Request) { j(w, 200, s.pipe().Stats()) })
	m.HandleFunc("POST /api/feed", func(w http.ResponseWriter, r *http.Request) {
		feed, exp := SampleFeed()
		j(w, 200, map[string]any{"result": s.pipe().Ingest(feed), "planted": exp})
	})
	m.HandleFunc("POST /api/events", func(w http.ResponseWriter, r *http.Request) {
		var batch []Event
		dec := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20))
		dec.DisallowUnknownFields()
		if err := dec.Decode(&batch); err != nil {
			j(w, 400, map[string]string{"error": "body must be a JSON array of events: " + err.Error()})
			return
		}
		if len(batch) == 0 || len(batch) > maxBatch {
			j(w, 400, map[string]string{"error": fmt.Sprintf("send 1 to %d events per request", maxBatch)})
			return
		}
		j(w, 200, s.pipe().Ingest(batch))
	})
	m.HandleFunc("POST /api/reset", func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		s.P = New(Clock)
		s.mu.Unlock()
		j(w, 200, s.pipe().Stats())
	})
	m.HandleFunc("GET /api/stuck", func(w http.ResponseWriter, r *http.Request) {
		st := s.pipe().Stuck()
		if st == nil {
			st = []StuckReturn{}
		}
		j(w, 200, map[string]any{"rules": ruleView(), "stuck": st})
	})
	m.HandleFunc("GET /api/rollups", func(w http.ResponseWriter, r *http.Request) { j(w, 200, s.pipe().Rollups()) })
	m.HandleFunc("GET /api/dead", func(w http.ResponseWriter, r *http.Request) {
		d := append([]DeadLetter{}, s.pipe().Dead()...)
		if len(d) > 40 {
			d = d[len(d)-40:]
		}
		j(w, 200, d)
	})
	m.HandleFunc("GET /api/returns/{id}", func(w http.ResponseWriter, r *http.Request) {
		ret, ok := s.pipe().Return(r.PathValue("id"))
		if !ok {
			j(w, 404, map[string]string{"error": "no such return"})
			return
		}
		j(w, 200, ret)
	})
	m.HandleFunc("GET /api/replay", func(w http.ResponseWriter, r *http.Request) { j(w, 200, s.pipe().Replay()) })
	m.HandleFunc("POST /api/bench", func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		if time.Since(s.lastRun) < 3*time.Second {
			s.mu.Unlock()
			j(w, 429, map[string]string{"error": "one benchmark every 3 seconds"})
			return
		}
		s.lastRun = time.Now()
		s.mu.Unlock()
		n, rate := Bench(60000)
		s.mu.Lock()
		s.last.N, s.last.Rate = n, rate
		out := s.last
		s.mu.Unlock()
		j(w, 200, out)
	})
	m.HandleFunc("GET /api/design", func(w http.ResponseWriter, r *http.Request) { j(w, 200, s.design()) })
	m.HandleFunc("GET /metrics", func(w http.ResponseWriter, r *http.Request) {
		st := s.pipe().Stats()
		var b strings.Builder
		for _, k := range []string{Applied, Duplicate, Conflict, Rejected} {
			fmt.Fprintf(&b, "retpipe_events_total{outcome=%q} %d\n", k, st.Outcomes[k])
		}
		fmt.Fprintf(&b, "retpipe_returns %d\nretpipe_late_arrivals_total %d\nretpipe_dead_letters %d\n", st.Returns, st.Late, st.DeadLeft)
		w.Header().Set("Content-Type", "text/plain; version=0.0.4")
		_, _ = w.Write([]byte(b.String()))
	})
	if s.Web != nil {
		m.Handle("GET /", http.FileServerFS(s.Web))
	}
	return m
}

func ruleView() []map[string]any {
	out := []map[string]any{}
	for _, r := range Rules {
		out = append(out, map[string]any{"name": r.Name, "after": r.After, "missing": r.Missing, "limit_hours": r.Limit.Hours(), "action": r.Action})
	}
	return out
}

type DesignItem struct {
	Area     string `json:"area"`
	Question string `json:"question"`
	Answer   string `json:"answer"`
	Evidence string `json:"evidence"`
}

func (s *Server) design() []DesignItem {
	st := s.pipe().Stats()
	s.mu.Lock()
	rate := s.last.Rate
	s.mu.Unlock()
	scale := "Press the benchmark button to measure it on this machine."
	if rate > 0 {
		scale = fmt.Sprintf("Last measured: %.0f events per second through one pipeline on this host, single core.", rate)
	}
	return []DesignItem{
		{"Scalability", "What is the unit that scales out?",
			"Events are independent except for one key, the return id. Partition the stream by return id and every partition applies its returns with no cross-talk; the single-process pipeline here is one partition.",
			scale},
		{"Scalability", "What does the database see?",
			"One insert per event keyed on (source, event_id), one upsert per return. Roll-ups are a periodic query over returns, not a write path.",
			"sql/schema.sql, sql/queries.sql"},
		{"Reliability", "What happens when a producer retries or a queue redelivers?",
			"At-least-once delivery is assumed. The (source, event_id) key makes a re-send a no-op, and the same key with a different payload is quarantined as a conflict instead of silently overwriting.",
			fmt.Sprintf("Outcomes so far: %v", st.Outcomes)},
		{"Reliability", "What happens when events arrive out of order?",
			"A return's status is its highest stage, and each stage keeps its earliest timestamp, so a late event fills a gap and never moves a return backwards.",
			fmt.Sprintf("%d events arrived after a later stage and were still applied. /api/replay rebuilds from the log in reverse order and compares digests.", st.Late)},
		{"Reliability", "How is a stuck return noticed?",
			"Four declared rules compare the age of the last stage with a limit. They are data, so changing a limit is a reviewed one-line change, and each finding names the action.",
			"GET /api/stuck"},
		{"Security", "Who may write which event?",
			"Each source may only emit its own event type; a kiosk cannot issue a refund. Anything else is rejected with a reason and kept in a bounded dead-letter list.",
			"source-not-allowed in the quarantine list"},
		{"Security", "What bounds the input?",
			"Request bodies are capped at 1 MiB and 5,000 events, unknown JSON fields are refused, ids and locations have length limits, timestamps more than five minutes ahead are rejected, and the service holds no personal data: returns are opaque ids.",
			"internal/rpipe/pipe.go validate()"},
		{"Testing", "What would make this change unsafe to ship?",
			"The eval scenario fails the build if a planted duplicate is applied twice, a planted stuck return is missed, a resend changes state, or a reverse-order replay gives a different digest.",
			"go test ./... and go run ./cmd/retpipe eval"},
	}
}
