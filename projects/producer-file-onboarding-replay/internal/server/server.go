package server

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net/http"
	"strings"
	"sync"

	"producerreplay/internal/onboard"
)

const maxSessions = 500

type app struct {
	mu       sync.Mutex
	sessions map[string]*onboard.Log
	order    []string
	model    *onboard.Model
}

type request struct {
	Carrier  string          `json:"carrier"`
	Mapping  onboard.Mapping `json:"mapping"`
	Approver string          `json:"approver"`
}

// log returns this visitor's private event log. Callers hold a.mu.
func (a *app) log(w http.ResponseWriter, r *http.Request) (*onboard.Log, string) {
	if c, err := r.Cookie("sid"); err == nil {
		if l := a.sessions[c.Value]; l != nil {
			return l, c.Value
		}
	}
	b := make([]byte, 16)
	_, _ = rand.Read(b)
	id := hex.EncodeToString(b)
	if len(a.order) >= maxSessions {
		delete(a.sessions, a.order[0])
		a.order = a.order[1:]
	}
	a.sessions[id] = onboard.NewLog()
	a.order = append(a.order, id)
	http.SetCookie(w, &http.Cookie{Name: "sid", Value: id, Path: "/", HttpOnly: true, SameSite: http.SameSiteLaxMode})
	return a.sessions[id], id
}

func reply(w http.ResponseWriter, status int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, status int, msg string) {
	reply(w, status, map[string]string{"error": msg})
}

func state(l *onboard.Log, c onboard.Carrier) map[string]any {
	headers, rows := c.Parse()
	live, version := l.Live(c.ID)
	var view *onboard.View
	if live != nil {
		v := onboard.Project(c.ID, *live)
		view = &v
	}
	return map[string]any{"carriers": onboard.Carriers, "carrier": c, "headers": headers, "rows": rows, "mapping": live, "version": version,
		"view": view, "log": l.Events, "fields": onboard.Fields, "lines": onboard.Lines, "levels": onboard.Levels}
}

func New(model *onboard.Model, page []byte) http.Handler {
	a := &app{sessions: map[string]*onboard.Log{}, model: model}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("content-type", "text/html; charset=utf-8")
		_, _ = w.Write(page)
	})
	mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, onboard.Eval()) })
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, r *http.Request) {
		c, ok := onboard.Find(r.URL.Query().Get("carrier"))
		if !ok {
			c = onboard.Carriers[0]
		}
		a.mu.Lock()
		defer a.mu.Unlock()
		l, _ := a.log(w, r)
		reply(w, 200, state(l, c))
	})
	post := func(path string, h func(http.ResponseWriter, *http.Request, onboard.Carrier, request)) {
		mux.HandleFunc("POST "+path, func(w http.ResponseWriter, r *http.Request) {
			var q request
			if json.NewDecoder(http.MaxBytesReader(w, r.Body, 32<<10)).Decode(&q) != nil {
				fail(w, 400, "body is not JSON")
				return
			}
			c, ok := onboard.Find(q.Carrier)
			if !ok {
				fail(w, 404, "unknown carrier")
				return
			}
			h(w, r, c, q)
		})
	}
	post("/api/preview", func(w http.ResponseWriter, r *http.Request, c onboard.Carrier, q request) {
		a.mu.Lock()
		defer a.mu.Unlock()
		l, _ := a.log(w, r)
		live, _ := l.Live(c.ID)
		next := onboard.Project(c.ID, q.Mapping)
		var before onboard.View
		if live != nil {
			before = onboard.Project(c.ID, *live)
		}
		reply(w, 200, map[string]any{"verdict": onboard.Verify(c.ID, q.Mapping, live), "diff": onboard.Compare(before, next), "view": next, "first": live == nil})
	})
	post("/api/publish", func(w http.ResponseWriter, r *http.Request, c onboard.Carrier, q request) {
		who := strings.TrimSpace(q.Approver)
		if who == "" || len(who) > 40 {
			fail(w, 400, "an approver name is required")
			return
		}
		a.mu.Lock()
		defer a.mu.Unlock()
		l, _ := a.log(w, r)
		live, version := l.Live(c.ID)
		if !onboard.Verify(c.ID, q.Mapping, live).OK {
			fail(w, 409, "this mapping fails a check and cannot go live")
			return
		}
		if len(l.Events) >= 200 {
			fail(w, 429, "this session's log is full; press Start over")
			return
		}
		m := q.Mapping
		l.Append("mapping.published", c.ID, fmt.Sprintf("v%d by %s", version+1, who), &m)
		l.Append("replay.completed", c.ID, "checksum "+onboard.Project(c.ID, m).Checksum(), nil)
		reply(w, 200, state(l, c))
	})
	post("/api/draft", func(w http.ResponseWriter, r *http.Request, c onboard.Carrier, _ request) {
		a.mu.Lock()
		_, id := a.log(w, r)
		a.mu.Unlock()
		reply(w, 200, a.model.Draft(r.Context(), c.ID, id))
	})
	post("/api/rebuild", func(w http.ResponseWriter, r *http.Request, c onboard.Carrier, _ request) {
		a.mu.Lock()
		defer a.mu.Unlock()
		l, _ := a.log(w, r)
		live, _ := l.Live(c.ID)
		if live == nil {
			fail(w, 409, "nothing is live for this carrier yet")
			return
		}
		fresh := &onboard.Log{}
		for _, e := range l.Events {
			fresh.Append(e.Type, e.Carrier, e.Note, e.Mapping)
		}
		again, _ := fresh.Live(c.ID)
		was, now := onboard.Project(c.ID, *live).Checksum(), onboard.Project(c.ID, *again).Checksum()
		reply(w, 200, map[string]any{"events": len(l.Events), "live": was, "rebuilt": now, "match": was == now})
	})
	post("/api/reset", func(w http.ResponseWriter, r *http.Request, c onboard.Carrier, _ request) {
		a.mu.Lock()
		defer a.mu.Unlock()
		l, id := a.log(w, r)
		*l = *onboard.NewLog()
		a.sessions[id] = l
		reply(w, 200, state(l, c))
	})
	return mux
}
