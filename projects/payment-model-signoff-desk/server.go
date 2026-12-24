package main

import (
	"bytes"
	"context"
	"errors"
	"io"
	"log"
	"net/http"
	"os"
	"path"
	"path/filepath"
	"regexp"
	"strings"
	"time"

	"github.com/99designs/gqlgen/graphql"
	gqlhandler "github.com/99designs/gqlgen/graphql/handler"
	"github.com/99designs/gqlgen/graphql/handler/extension"
	"github.com/99designs/gqlgen/graphql/handler/transport"
	"github.com/vektah/gqlparser/v2/gqlerror"

	"signoffdesk/graph"
	"signoffdesk/store"
)

const maxBody = 64 << 10

var roomID = regexp.MustCompile(`^[a-z0-9]{8,32}$`)

func handler(s *store.Store, dist string) http.Handler {
	api := gqlhandler.New(graph.NewExecutableSchema(graph.Config{Resolvers: &graph.Resolver{Store: s}}))
	api.AddTransport(transport.POST{})
	api.Use(extension.Introspection{})
	api.Use(extension.FixedComplexityLimit(400))
	api.SetErrorPresenter(func(ctx context.Context, err error) *gqlerror.Error {
		e := graphql.DefaultErrorPresenter(ctx, err)
		var known *gqlerror.Error
		switch {
		case errors.Is(err, store.ErrNoPlan):
			e.Message = "This plan is no longer here. Open the list of plans again."
		case errors.As(err, &known) && known.Unwrap() == nil:
			// The request itself was malformed: gqlgen's own message says how.
		default:
			log.Print("graphql: ", err)
			e.Message = "The database did not answer. Nothing was saved. Try again in a moment."
		}
		return e
	})
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
		defer cancel()
		if s.Ping(ctx) != nil {
			http.Error(w, "database not answering", http.StatusServiceUnavailable)
			return
		}
		_, _ = w.Write([]byte("ok"))
	})
	mux.HandleFunc("POST /graphql", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "private, no-store")
		room := r.Header.Get("X-Room")
		if !roomID.MatchString(room) {
			sayNo(w, http.StatusUnprocessableEntity, "The X-Room header names your own copy of the data: 8 to 32 small letters or digits.")
			return
		}
		body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxBody))
		if err != nil {
			sayNo(w, http.StatusRequestEntityTooLarge, "This request is too long.")
			return
		}
		r.Body = io.NopCloser(bytes.NewReader(body))
		if err := s.Enter(r.Context(), room); err != nil {
			log.Print("room: ", err)
			sayNo(w, http.StatusServiceUnavailable, "The database did not answer. Nothing was saved. Try again in a moment.")
			return
		}
		api.ServeHTTP(w, r.WithContext(graph.WithRoom(r.Context(), room)))
	})
	mux.Handle("GET /", screens(dist))
	return secure(mux)
}

func sayNo(w http.ResponseWriter, code int, msg string) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_, _ = w.Write([]byte(`{"data":null,"errors":[{"message":"` + msg + `"}]}`))
}

func screens(dist string) http.Handler {
	files := http.FileServer(http.Dir(dist))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		clean := path.Clean(r.URL.Path)
		if strings.HasPrefix(clean, "/assets/") {
			if _, err := os.Stat(filepath.Join(dist, filepath.FromSlash(clean))); err != nil {
				http.NotFound(w, r)
				return
			}
			w.Header().Set("Cache-Control", "public, max-age=31536000, immutable")
			files.ServeHTTP(w, r)
			return
		}
		w.Header().Set("Cache-Control", "no-cache")
		if clean != "/" {
			if _, err := os.Stat(filepath.Join(dist, filepath.FromSlash(clean))); err == nil {
				files.ServeHTTP(w, r)
				return
			}
		}
		http.ServeFile(w, r, filepath.Join(dist, "index.html"))
	})
}

func secure(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("Referrer-Policy", "no-referrer")
		h.Set("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; base-uri 'none'; object-src 'none'; form-action 'self'")
		next.ServeHTTP(w, r)
	})
}
