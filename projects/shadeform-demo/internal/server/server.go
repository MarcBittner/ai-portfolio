package server

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"net/http"
	"strconv"
	"sync"
	"time"

	"shadeform-demo/internal/exchange"
)

const maxSessions = 300

type session struct {
	store *exchange.Store
	seen  time.Time
}

type Server struct {
	mu       sync.Mutex
	sessions map[string]*session
	web      fs.FS
}

func New(web fs.FS) *Server {
	return &Server{sessions: map[string]*session{}, web: web}
}

func (sv *Server) store(w http.ResponseWriter, r *http.Request) *exchange.Store {
	sv.mu.Lock()
	defer sv.mu.Unlock()
	if c, err := r.Cookie("sid"); err == nil {
		if s, ok := sv.sessions[c.Value]; ok {
			s.seen = time.Now()
			return s.store
		}
	}
	if len(sv.sessions) >= maxSessions {
		oldest, at := "", time.Now().Add(time.Hour)
		for id, s := range sv.sessions {
			if s.seen.Before(at) {
				oldest, at = id, s.seen
			}
		}
		delete(sv.sessions, oldest)
	}
	b := make([]byte, 12)
	_, _ = rand.Read(b)
	id := hex.EncodeToString(b)
	s := &session{store: exchange.NewStore(), seen: time.Now()}
	sv.sessions[id] = s
	http.SetCookie(w, &http.Cookie{Name: "sid", Value: id, Path: "/", HttpOnly: true, SameSite: http.SameSiteLaxMode, MaxAge: 6 * 3600})
	return s.store
}

type handler func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error)

func (sv *Server) api(h handler) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		st := sv.store(w, r)
		out, err := h(st, w, r)
		w.Header().Set("Content-Type", "application/json")
		w.Header().Set("Cache-Control", "no-store")
		status := http.StatusOK
		switch {
		case err == nil:
		case errors.Is(err, exchange.ErrNotFound):
			status = http.StatusNotFound
		case errors.Is(err, exchange.ErrInvalid):
			status = http.StatusBadRequest
		case errors.Is(err, exchange.ErrNoCapacity):
			status = http.StatusBadGateway
		default:
			status = http.StatusInternalServerError
		}
		w.WriteHeader(status)
		if err != nil {
			body := map[string]any{"error": err.Error()}
			if errors.Is(err, exchange.ErrNoCapacity) {
				body["instance"] = out
			}
			_ = json.NewEncoder(w).Encode(body)
			return
		}
		_ = json.NewEncoder(w).Encode(out)
	}
}

func decode(r *http.Request, v any) error {
	dec := json.NewDecoder(io.LimitReader(r.Body, 1<<16))
	dec.DisallowUnknownFields()
	if err := dec.Decode(v); err != nil {
		return fmt.Errorf("%w: %v", exchange.ErrInvalid, err)
	}
	return nil
}

func baseURL(r *http.Request) string {
	scheme := "http"
	if r.Header.Get("X-Forwarded-Proto") == "https" || r.TLS != nil {
		scheme = "https"
	}
	return scheme + "://" + r.Host
}

func (sv *Server) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"status":"ok"}`))
	})
	mux.Handle("GET /", http.FileServer(http.FS(sv.web)))

	mux.HandleFunc("GET /api/meta", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		return st.Meta(), nil
	}))
	mux.HandleFunc("GET /api/offers", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		q := r.URL.Query()
		minCount, _ := strconv.Atoi(q.Get("min_count"))
		maxPrice, _ := strconv.ParseFloat(q.Get("max_price"), 64)
		return st.ListOffers(exchange.OfferFilter{
			GPU: q.Get("gpu"), Region: q.Get("region"), Interconnect: q.Get("interconnect"),
			Provider: q.Get("provider"), Availability: q.Get("availability"),
			MinCount: minCount, MaxPrice: maxPrice, Sort: q.Get("sort"),
		}), nil
	}))
	mux.HandleFunc("POST /api/fit", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		var req exchange.FitRequest
		if err := decode(r, &req); err != nil {
			return nil, err
		}
		return st.Fits(req)
	}))
	mux.HandleFunc("POST /api/launch", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		var req exchange.LaunchRequest
		if err := decode(r, &req); err != nil {
			return nil, err
		}
		in, err := st.Launch(req, baseURL(r))
		if err != nil && errors.Is(err, exchange.ErrNoCapacity) {
			return in, err
		}
		if err != nil {
			return nil, err
		}
		return in, nil
	}))
	mux.HandleFunc("GET /api/instances", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		return st.ListInstances(), nil
	}))
	mux.HandleFunc("POST /api/providers/{id}/outage", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		var body struct {
			Down bool `json:"down"`
		}
		if err := decode(r, &body); err != nil {
			return nil, err
		}
		return st.SetOutage(r.PathValue("id"), body.Down)
	}))
	mux.HandleFunc("POST /api/rate-window/reset", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		st.NewRateWindow()
		return st.ListProviders(), nil
	}))

	mux.HandleFunc("GET /api/quote-scenarios", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		return exchange.Scenarios(), nil
	}))
	mux.HandleFunc("GET /api/quotes", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		return st.ListQuoteRequests(), nil
	}))
	mux.HandleFunc("POST /api/quotes", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		var in exchange.QuoteInput
		if err := decode(r, &in); err != nil {
			return nil, err
		}
		return st.RequestQuotes(in)
	}))
	mux.HandleFunc("POST /api/quotes/{id}/accept", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		var body struct {
			ProviderID string `json:"provider_id"`
		}
		if err := decode(r, &body); err != nil {
			return nil, err
		}
		return st.AcceptQuote(r.PathValue("id"), body.ProviderID)
	}))

	mux.HandleFunc("GET /api/listings", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		return st.ListListings(), nil
	}))
	mux.HandleFunc("POST /api/providers/{id}/listings", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		var req exchange.ListingRequest
		if err := decode(r, &req); err != nil {
			return nil, err
		}
		return st.ListCapacity(r.PathValue("id"), req)
	}))
	mux.HandleFunc("POST /api/listings/{id}/recall", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		return st.Recall(r.PathValue("id"))
	}))

	mux.HandleFunc("GET /api/fleet", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		return st.Fleet(), nil
	}))
	mux.HandleFunc("POST /api/fleet/{id}/sell", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		return st.SellIdle(r.PathValue("id"))
	}))
	mux.HandleFunc("POST /api/fleet/{id}/recall", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		c, res, err := st.RecallIdle(r.PathValue("id"))
		if err != nil {
			return nil, err
		}
		return map[string]any{"cluster": c, "recall": res}, nil
	}))

	mux.HandleFunc("POST /api/reset", sv.api(func(st *exchange.Store, w http.ResponseWriter, r *http.Request) (any, error) {
		st.Reset()
		return map[string]string{"status": "reset"}, nil
	}))
	return mux
}
