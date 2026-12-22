package main

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"

	"live-game-stream-desk/internal/stream"
)

const (
	preroll     = 14 * time.Second
	maxGame     = 10 * time.Minute
	maxSessions = 200
	maxPlays    = 12
)

type play struct {
	At   float64 `json:"at"`
	Team string  `json:"team"`
}

type session struct {
	start   time.Time
	ended   float64
	changes []stream.Change
	plays   []play
}

func (s *session) now() float64 {
	if s.ended > 0 {
		return s.ended
	}
	return min(time.Since(s.start).Seconds(), maxGame.Seconds())
}

func (s *session) over() bool { return s.ended > 0 || time.Since(s.start) >= maxGame }

type server struct {
	mu       sync.Mutex
	sessions map[string]*session
	order    []string
	media    string
	clips    chan struct{}
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	writeJSON(w, code, map[string]string{"error": msg})
}

func (s *server) create(w http.ResponseWriter, _ *http.Request) {
	b := make([]byte, 8)
	_, _ = rand.Read(b)
	id := hex.EncodeToString(b)
	s.mu.Lock()
	defer s.mu.Unlock()
	s.sessions[id] = &session{start: time.Now().Add(-preroll), changes: []stream.Change{{Network: "good"}}, plays: []play{}}
	s.order = append(s.order, id)
	if len(s.order) > maxSessions {
		delete(s.sessions, s.order[0])
		s.order = s.order[1:]
	}
	writeJSON(w, http.StatusCreated, map[string]string{"id": id})
}

// locked runs fn on the session named in the path while holding the lock.
func (s *server) locked(fn func(http.ResponseWriter, *http.Request, *session)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		defer s.mu.Unlock()
		g, ok := s.sessions[strings.TrimSuffix(r.PathValue("id"), ".m3u8")]
		if !ok {
			fail(w, http.StatusNotFound, "that game has ended on the server; start a new one")
			return
		}
		fn(w, r, g)
	}
}

type event struct {
	At   float64 `json:"at"`
	Text string  `json:"text"`
}

var networkText = map[string]string{"good": "Phone has a good signal", "crowded": "Crowded network: the upload slowed", "weak": "Weak signal", "lost": "Phone lost signal"}

func timeline(g *session, segs []stream.Segment) []event {
	out := []event{}
	for _, c := range g.changes[1:] {
		out = append(out, event{c.At, networkText[c.Network]})
	}
	rung, lost := 0, 0
	var lostFrom float64
	flush := func(at float64) {
		if lost > 0 {
			out = append(out, event{at, fmt.Sprintf("%d s of the game never reached viewers (filmed from %s)", lost*int(stream.SegmentSec), clock(lostFrom))})
			lost = 0
		}
	}
	for _, x := range segs {
		if x.Lost {
			if lost == 0 {
				lostFrom = float64(x.Index) * stream.SegmentSec
			}
			lost++
			continue
		}
		flush(x.Arrived)
		if x.Rung != rung {
			out = append(out, event{x.Arrived, "Phone now sends " + stream.Ladder[x.Rung].Name})
			rung = x.Rung
		}
	}
	flush(g.now())
	for _, p := range g.plays {
		out = append(out, event{p.At, p.Team + " scored (marked on the phone)"})
	}
	return out
}

func clock(sec float64) string { return fmt.Sprintf("%d:%02d", int(sec)/60, int(sec)%60) }

func verdict(g *session, segs []stream.Segment) (level, headline, tell string) {
	if g.over() {
		return "ok", "Game over. The replay holds everything that reached the server.", "The replay is ready."
	}
	age := g.now()
	for i := len(segs) - 1; i >= 0; i-- {
		if !segs[i].Lost {
			age = g.now() - float64(segs[i].Index+1)*stream.SegmentSec
			break
		}
	}
	network := g.changes[len(g.changes)-1].Network
	switch {
	case age > 9:
		return "bad", fmt.Sprintf("Viewers are waiting: nothing new for %.0f s.", age), "The filming phone is struggling to upload. Ask the person filming to move somewhere with better signal. Your own connection is not the problem."
	case len(segs) > 0 && segs[len(segs)-1].Lost:
		return "bad", "Part of the game is being skipped.", "Some seconds were not uploaded in time. The stream jumps ahead to stay live."
	case len(segs) > 0 && segs[len(segs)-1].Rung > 0:
		return "warn", "On screen, at lower quality.", "The picture is softer because the filming phone has a slow connection. It sharpens by itself when the signal returns."
	case network != "good":
		return "warn", "Network changed: watching what the next uploads do.", "Nothing to do yet."
	}
	return "ok", "Families can see the game.", "The stream is healthy. If one viewer has trouble, check their own connection."
}

func (s *server) state(w http.ResponseWriter, _ *http.Request, g *session) {
	now := g.now()
	segs := stream.Simulate(g.changes, now)
	level, headline, tell := verdict(g, segs)
	recent := segs[max(len(segs)-30, 0):]
	last := g.changes[len(g.changes)-1]
	clips := []map[string]any{}
	for i, p := range g.plays {
		files, missing, ready := stream.ClipPlan(segs, p.At)
		clips = append(clips, map[string]any{"n": i, "team": p.Team, "at": p.At, "ready": ready && len(files) > 0, "settled": ready, "missingSec": missing})
	}
	writeJSON(w, http.StatusOK, map[string]any{
		"now": now, "startMs": g.start.UnixMilli(), "ended": g.over(), "network": last.Network, "fixed": last.Fixed,
		"level": level, "headline": headline, "tell": tell, "summary": stream.Summarize(segs), "segments": recent,
		"published": len(segs), "timeline": timeline(g, segs), "plays": g.plays, "clips": clips,
	})
}

func (s *server) network(w http.ResponseWriter, r *http.Request, g *session) {
	var in struct {
		Network string `json:"network"`
		Fixed   bool   `json:"fixed"`
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024)).Decode(&in) != nil {
		fail(w, http.StatusBadRequest, "bad request")
		return
	}
	if _, ok := stream.Networks[in.Network]; !ok {
		fail(w, http.StatusBadRequest, "unknown network")
		return
	}
	if g.over() || len(g.changes) >= 100 {
		fail(w, http.StatusConflict, "this game has ended; start a new one")
		return
	}
	g.changes = append(g.changes, stream.Change{At: g.now(), Network: in.Network, Fixed: in.Fixed})
	w.WriteHeader(http.StatusNoContent)
}

func (s *server) play(w http.ResponseWriter, r *http.Request, g *session) {
	var in struct {
		Team string `json:"team"`
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024)).Decode(&in) != nil || (in.Team != "Hawks" && in.Team != "Otters") {
		fail(w, http.StatusBadRequest, "team must be Hawks or Otters")
		return
	}
	if g.over() || len(g.plays) >= maxPlays {
		fail(w, http.StatusConflict, "no more plays in this game; start a new one")
		return
	}
	g.plays = append(g.plays, play{At: g.now(), Team: in.Team})
	w.WriteHeader(http.StatusNoContent)
}

func (s *server) end(w http.ResponseWriter, _ *http.Request, g *session) {
	if !g.over() {
		g.ended = g.now()
	}
	w.WriteHeader(http.StatusNoContent)
}

func (s *server) playlist(vod bool) http.HandlerFunc {
	return s.locked(func(w http.ResponseWriter, _ *http.Request, g *session) {
		if vod && !g.over() {
			fail(w, http.StatusConflict, "the replay is ready when the game ends")
			return
		}
		w.Header().Set("Content-Type", "application/vnd.apple.mpegurl")
		w.Header().Set("Cache-Control", "no-store")
		fmt.Fprint(w, stream.Playlist(stream.Simulate(g.changes, g.now()), g.start, vod))
	})
}

func (s *server) clip(w http.ResponseWriter, r *http.Request) {
	var files []string
	found := false
	s.mu.Lock()
	if g, ok := s.sessions[r.PathValue("id")]; ok {
		if n, err := strconv.Atoi(r.PathValue("n")); err == nil && n >= 0 && n < len(g.plays) {
			files, _, found = stream.ClipPlan(stream.Simulate(g.changes, g.now()), g.plays[n].At)
		}
	}
	s.mu.Unlock()
	if !found || len(files) == 0 {
		fail(w, http.StatusConflict, "that clip has not reached the server")
		return
	}
	s.clips <- struct{}{}
	defer func() { <-s.clips }()
	path, err := s.cut(r.Context(), files)
	if err != nil {
		log.Printf("clip: %v", err)
		fail(w, http.StatusInternalServerError, "the clip could not be cut")
		return
	}
	defer os.RemoveAll(filepath.Dir(path))
	w.Header().Set("Content-Type", "video/mp4")
	http.ServeFile(w, r, path)
}

// cut joins segments into an MP4 without re-encoding.
func (s *server) cut(ctx context.Context, files []string) (string, error) {
	dir, err := os.MkdirTemp("", "clip")
	if err != nil {
		return "", err
	}
	var list strings.Builder
	for _, f := range files {
		abs, err := filepath.Abs(filepath.Join(s.media, f))
		if err != nil {
			return "", err
		}
		fmt.Fprintf(&list, "file '%s'\n", abs)
	}
	listPath, out := filepath.Join(dir, "list.txt"), filepath.Join(dir, "clip.mp4")
	if err := os.WriteFile(listPath, []byte(list.String()), 0o600); err != nil {
		return "", err
	}
	ctx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, "ffmpeg", "-v", "error", "-f", "concat", "-safe", "0", "-i", listPath, "-c", "copy", "-bsf:a", "aac_adtstoasc", "-movflags", "+faststart", out)
	if msg, err := cmd.CombinedOutput(); err != nil {
		os.RemoveAll(dir)
		return "", fmt.Errorf("%w: %s", err, msg)
	}
	return out, nil
}

func compare(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusOK, map[string]any{
		"adaptive": stream.Summarize(stream.Simulate(stream.RoughStretch(false), 90)),
		"fixed":    stream.Summarize(stream.Simulate(stream.RoughStretch(true), 90)),
		"ladder":   stream.Ladder,
	})
}

func newHandler(media, web string) http.Handler {
	s := &server{sessions: map[string]*session{}, media: media, clips: make(chan struct{}, 2)}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { writeJSON(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/compare", compare)
	mux.HandleFunc("POST /api/games", s.create)
	mux.HandleFunc("GET /api/games/{id}", s.locked(s.state))
	mux.HandleFunc("POST /api/games/{id}/network", s.locked(s.network))
	mux.HandleFunc("POST /api/games/{id}/plays", s.locked(s.play))
	mux.HandleFunc("POST /api/games/{id}/end", s.locked(s.end))
	mux.HandleFunc("GET /api/games/{id}/clips/{n}", s.clip)
	mux.HandleFunc("GET /live/{id}", s.playlist(false))
	mux.HandleFunc("GET /vod/{id}", s.playlist(true))
	mux.Handle("GET /media/", http.StripPrefix("/media/", http.FileServer(http.Dir(media))))
	mux.Handle("GET /", http.FileServer(http.Dir(web)))
	return mux
}

func env(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func main() {
	h := newHandler(env("MEDIA_DIR", "media"), env("WEB_DIR", "web/dist"))
	addr := ":" + env("PORT", "8080")
	log.Printf("listening on %s", addr)
	log.Fatal((&http.Server{Addr: addr, Handler: h, ReadHeaderTimeout: 10 * time.Second}).ListenAndServe())
}
