package main

import (
	"crypto/rand"
	"embed"
	"encoding/hex"
	"encoding/json"
	"io/fs"
	"net/http"
	"slices"
	"sync"
	"time"
)

//go:embed static
var static embed.FS

const (
	maxRooms   = 20
	matchLimit = 3 * time.Minute
	idleLimit  = 30 * time.Second
	cookieName = "match"
)

const fullMessage = "All 20 practice matches are in use right now. Each one ends after three minutes at most, so please try again shortly."

type app struct {
	store *Store
	url   string

	mu    sync.Mutex
	rooms map[string]*Room
	limit time.Duration
}

func newApp(url string) (*app, error) {
	store, err := OpenStore(url)
	if err != nil {
		return nil, err
	}
	return &app{store: store, url: url, rooms: map[string]*Room{}, limit: matchLimit}, nil
}

// reap ends matches that are over or that nobody is watching any more.
func (a *app) reap(now time.Time) {
	a.mu.Lock()
	var old []*Room
	for id, r := range a.rooms {
		r.mu.Lock()
		done := now.Sub(r.begun) >= a.limit || now.Sub(r.touched) >= idleLimit
		r.mu.Unlock()
		if done {
			delete(a.rooms, id)
			old = append(old, r)
		}
	}
	a.mu.Unlock()
	for _, r := range old {
		r.close()
	}
}

func (a *app) closeAll() {
	a.reap(time.Now().Add(24 * time.Hour))
}

func (a *app) room(req *http.Request) *Room {
	c, err := req.Cookie(cookieName)
	if err != nil {
		return nil
	}
	a.mu.Lock()
	defer a.mu.Unlock()
	return a.rooms[c.Value]
}

func reply(w http.ResponseWriter, code int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(body)
}

func refuse(w http.ResponseWriter, code int, message string) {
	reply(w, code, map[string]string{"message": message})
}

func (a *app) start(w http.ResponseWriter, req *http.Request) {
	if r := a.room(req); r != nil {
		reply(w, http.StatusOK, r.snapshot(a.limit))
		return
	}
	a.reap(time.Now())
	a.mu.Lock()
	defer a.mu.Unlock()
	if len(a.rooms) >= maxRooms {
		refuse(w, http.StatusConflict, fullMessage)
		return
	}
	b := make([]byte, 16)
	_, _ = rand.Read(b)
	id := hex.EncodeToString(b)
	r, err := newRoom(id, a.url, a.store)
	if err != nil {
		refuse(w, http.StatusServiceUnavailable, "A match could not be started. Please try again.")
		return
	}
	a.rooms[id] = r
	http.SetCookie(w, &http.Cookie{Name: cookieName, Value: id, Path: "/", HttpOnly: true, SameSite: http.SameSiteStrictMode})
	reply(w, http.StatusOK, r.snapshot(a.limit))
}

// act runs one change on the visitor's own match.
func (a *app) act(do func(*Room, *http.Request) error) http.HandlerFunc {
	return func(w http.ResponseWriter, req *http.Request) {
		r := a.room(req)
		if r == nil {
			refuse(w, http.StatusConflict, "This match has ended. Start a new one.")
			return
		}
		if err := do(r, req); err != nil {
			refuse(w, http.StatusConflict, err.Error())
			return
		}
		reply(w, http.StatusOK, r.snapshot(a.limit))
	}
}

func (a *app) handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, req *http.Request) {
		if err := a.store.Ping(req.Context()); err != nil {
			refuse(w, http.StatusServiceUnavailable, "the store does not answer")
			return
		}
		reply(w, http.StatusOK, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, req *http.Request) {
		if r := a.room(req); r != nil {
			reply(w, http.StatusOK, r.snapshot(a.limit))
			return
		}
		reply(w, http.StatusOK, map[string]string{"phase": "over"})
	})
	mux.HandleFunc("POST /api/start", a.start)
	mux.HandleFunc("POST /api/kill", a.act(func(r *Room, _ *http.Request) error { return r.Kill() }))
	mux.HandleFunc("POST /api/freeze", a.act(func(r *Room, _ *http.Request) error { return r.Freeze() }))
	mux.HandleFunc("POST /api/interval", a.act(func(r *Room, req *http.Request) error {
		var in struct {
			Seconds int `json:"seconds"`
		}
		body := http.MaxBytesReader(nil, req.Body, 100)
		if json.NewDecoder(body).Decode(&in) != nil || !slices.Contains(intervalChoices, in.Seconds) {
			return errBadInterval
		}
		return r.SetInterval(in.Seconds * 10)
	}))
	// Reset ends this visitor's match; the page then asks for a new one.
	mux.HandleFunc("POST /api/reset", func(w http.ResponseWriter, req *http.Request) {
		if r := a.room(req); r != nil {
			a.mu.Lock()
			delete(a.rooms, r.id)
			a.mu.Unlock()
			r.close()
		}
		reply(w, http.StatusOK, map[string]string{"phase": "over"})
	})
	files, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServerFS(files))
	return http.HandlerFunc(func(w http.ResponseWriter, req *http.Request) {
		w.Header().Set("Content-Security-Policy", "default-src 'self'")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		mux.ServeHTTP(w, req)
	})
}
