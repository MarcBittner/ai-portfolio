// Package api is the HTTP side: it reads requests, calls the store, and turns
// refusals into answers a client can act on.
package api

import (
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"log"
	"net/http"
	"regexp"
	"strconv"

	"versemerge/internal/merge"
	"versemerge/internal/store"
	"versemerge/internal/usfm"
)

//go:embed web
var web embed.FS

const (
	maxPiece  = 32 << 10
	maxJSON   = 256 << 10
	maxMerge  = 3 << 20
	maxDevice = 40
)

var workspace = regexp.MustCompile(`^[A-Za-z0-9-]{1,40}$`)

type server struct {
	st *store.Store
	// Whole books are large in memory, so only a few are merged at a time.
	merging chan struct{}
}

type handler func(w http.ResponseWriter, r *http.Request, ws string) (int, any, error)

func New(st *store.Store) http.Handler {
	s := &server{st, make(chan struct{}, 2)}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) {
		if err := st.Ping(r.Context()); err != nil {
			log.Print(err)
			reply(w, 500, map[string]string{"status": "the database does not answer"})
			return
		}
		reply(w, 200, map[string]string{"status": "ok"})
	})
	for pattern, h := range map[string]handler{
		"GET /api/desk":                     s.desk,
		"GET /api/revisions/{n}/usfm":       s.revisionText,
		"POST /api/uploads":                 s.announce,
		"PATCH /api/uploads/{id}":           s.piece,
		"POST /api/uploads/{id}/commit":     s.commit,
		"POST /api/conflicts/{id}/decision": s.decide,
		"POST /api/checks":                  s.check,
		"POST /api/releases":                s.release,
		"GET /api/releases/{n}/usfm":        s.releaseText,
		"POST /api/reset":                   s.reset,
		"POST /api/merge":                   s.merge,
	} {
		mux.HandleFunc(pattern, wrap(h))
	}
	mux.HandleFunc("/api/", func(w http.ResponseWriter, r *http.Request) {
		problem(w, &store.Error{Status: 404, Code: "no_such_address", Message: "There is no such address or method."})
	})
	files, err := fs.Sub(web, "web")
	if err != nil {
		panic(err)
	}
	static := http.FileServerFS(files)
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "no-cache")
		w.Header().Set("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		static.ServeHTTP(w, r)
	})
	return mux
}

func wrap(h handler) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		ws := r.Header.Get("X-Workspace")
		if ws == "" {
			ws = r.URL.Query().Get("workspace")
		}
		if ws == "" {
			ws = "shared"
		}
		if !workspace.MatchString(ws) {
			problem(w, bad("bad_workspace", "X-Workspace takes up to 40 letters, digits and hyphens."))
			return
		}
		status, body, err := h(w, r, ws)
		if err != nil {
			problem(w, err)
			return
		}
		if text, ok := body.(file); ok {
			w.Header().Set("Content-Type", "text/plain; charset=utf-8")
			w.Header().Set("Content-Disposition", fmt.Sprintf(`attachment; filename="%s"`, text.name))
			_, _ = io.WriteString(w, text.text)
			return
		}
		reply(w, status, body)
	}
}

type file struct{ name, text string }

func reply(w http.ResponseWriter, status int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(body)
}

func problem(w http.ResponseWriter, err error) {
	var e *store.Error
	var big *http.MaxBytesError
	switch {
	case errors.As(err, &e):
	case errors.As(err, &big):
		e = &store.Error{Status: 413, Code: "too_large", Message: fmt.Sprintf("At most %d KB fit in this request.", big.Limit>>10)}
	default:
		log.Print(err)
		e = &store.Error{Status: 500, Code: "internal", Message: "The server failed. Nothing was changed."}
	}
	reply(w, e.Status, map[string]any{"error": e})
}

func bad(code, format string, a ...any) *store.Error {
	return &store.Error{Status: 422, Code: code, Message: fmt.Sprintf(format, a...)}
}

func read(w http.ResponseWriter, r *http.Request, limit int64, into any) error {
	d := json.NewDecoder(http.MaxBytesReader(w, r.Body, limit))
	d.DisallowUnknownFields()
	if err := d.Decode(into); err != nil {
		var big *http.MaxBytesError
		if errors.As(err, &big) {
			return err
		}
		return &store.Error{Status: 400, Code: "bad_json", Message: "The request body is not the JSON this address expects."}
	}
	return nil
}

func number(r *http.Request, name string) (int, error) {
	n, err := strconv.Atoi(r.PathValue(name))
	if err != nil {
		return 0, &store.Error{Status: 404, Code: "not_found", Message: "The address needs a number."}
	}
	return n, nil
}

func (s *server) desk(_ http.ResponseWriter, r *http.Request, ws string) (int, any, error) {
	d, err := s.st.Desk(r.Context(), ws)
	return 200, d, err
}

func (s *server) announce(w http.ResponseWriter, r *http.Request, ws string) (int, any, error) {
	var in struct {
		Device string `json:"device"`
		Base   int    `json:"base_revision"`
		Size   int    `json:"size"`
		SHA    string `json:"sha256"`
	}
	if err := read(w, r, maxJSON, &in); err != nil {
		return 0, nil, err
	}
	sum, err := hex.DecodeString(in.SHA)
	switch {
	case in.Device == "" || len(in.Device) > maxDevice:
		return 0, nil, bad("bad_device", "device takes 1 to %d characters.", maxDevice)
	case in.Size < 1:
		return 0, nil, bad("bad_size", "size is the length of the file in bytes.")
	case in.Size > store.MaxUpload:
		return 0, nil, &store.Error{Status: 413, Code: "too_large", Message: fmt.Sprintf("The practice project takes files up to %d KB. Merge a whole book under Your own files.", store.MaxUpload>>10)}
	case err != nil || len(sum) != 32:
		return 0, nil, bad("bad_checksum", "sha256 is the checksum of the file, 64 hex digits.")
	}
	u, err := s.st.Announce(r.Context(), ws, store.Upload{Device: in.Device, Base: in.Base, Size: in.Size, SHA: hex.EncodeToString(sum)})
	return 200, u, err
}

func (s *server) piece(w http.ResponseWriter, r *http.Request, ws string) (int, any, error) {
	offset, err := strconv.Atoi(r.Header.Get("Upload-Offset"))
	if err != nil || offset < 0 {
		return 0, nil, bad("bad_offset", "The header Upload-Offset says where the piece starts.")
	}
	piece, err := io.ReadAll(http.MaxBytesReader(w, r.Body, maxPiece))
	var big *http.MaxBytesError
	switch {
	case errors.As(err, &big):
		return 0, nil, err
	case err != nil:
		// The line dropped inside the piece: half a piece is never stored.
		return 0, nil, &store.Error{Status: 400, Code: "cut_off", Message: "The piece did not arrive whole. Nothing was stored."}
	case len(piece) == 0:
		return 0, nil, bad("empty_piece", "The piece is empty.")
	}
	u, err := s.st.Append(r.Context(), ws, r.PathValue("id"), offset, piece)
	return 200, u, err
}

func (s *server) commit(_ http.ResponseWriter, r *http.Request, ws string) (int, any, error) {
	rec, err := s.st.Commit(r.Context(), ws, r.PathValue("id"))
	return 200, rec, err
}

func (s *server) decide(w http.ResponseWriter, r *http.Request, ws string) (int, any, error) {
	id, err := number(r, "id")
	if err != nil {
		return 0, nil, err
	}
	var in struct {
		merge.Decision
		Revision int `json:"revision"`
	}
	if err := read(w, r, maxJSON, &in); err != nil {
		return 0, nil, err
	}
	n, err := s.st.Decide(r.Context(), ws, int64(id), in.Take, in.Text, in.Revision)
	return 200, map[string]int{"revision": n}, err
}

func (s *server) check(w http.ResponseWriter, r *http.Request, ws string) (int, any, error) {
	var in struct {
		Revision int      `json:"revision"`
		Verses   []string `json:"verses"`
	}
	if err := read(w, r, maxJSON, &in); err != nil {
		return 0, nil, err
	}
	if len(in.Verses) == 0 {
		return 0, nil, bad("no_verses", `"verses" lists what was checked, for example ["1:5"].`)
	}
	return 200, map[string]any{"checked": in.Verses}, s.st.Check(r.Context(), ws, in.Revision, in.Verses)
}

func (s *server) release(w http.ResponseWriter, r *http.Request, ws string) (int, any, error) {
	var in struct {
		Revision int `json:"revision"`
	}
	if err := read(w, r, maxJSON, &in); err != nil {
		return 0, nil, err
	}
	rel, created, err := s.st.Release(r.Context(), ws, in.Revision)
	if created {
		return 201, rel, err
	}
	return 200, rel, err
}

func (s *server) releaseText(_ http.ResponseWriter, r *http.Request, ws string) (int, any, error) {
	n, err := number(r, "n")
	if err != nil {
		return 0, nil, err
	}
	text, err := s.st.ReleaseText(r.Context(), ws, n)
	return 200, file{fmt.Sprintf("release-%d.usfm", n), text}, err
}

func (s *server) revisionText(_ http.ResponseWriter, r *http.Request, ws string) (int, any, error) {
	n, err := number(r, "n")
	if err != nil {
		return 0, nil, err
	}
	text, err := s.st.RevisionText(r.Context(), ws, n)
	return 200, file{fmt.Sprintf("revision-%d.usfm", n), text}, err
}

func (s *server) reset(_ http.ResponseWriter, r *http.Request, ws string) (int, any, error) {
	return 200, map[string]string{"status": "reset"}, s.st.Reset(r.Context(), ws)
}

// merge works on three files from the request and stores nothing.
func (s *server) merge(w http.ResponseWriter, r *http.Request, _ string) (int, any, error) {
	select {
	case s.merging <- struct{}{}:
		defer func() { <-s.merging }()
	case <-r.Context().Done():
		return 0, nil, r.Context().Err()
	}
	var in struct {
		Base      string                    `json:"base"`
		Server    string                    `json:"server"`
		Incoming  string                    `json:"incoming"`
		Decisions map[string]merge.Decision `json:"decisions"`
	}
	if err := read(w, r, maxMerge, &in); err != nil {
		return 0, nil, err
	}
	var books [3]usfm.Book
	for i, f := range []struct{ field, name, text string }{
		{"base", "The shared start", in.Base}, {"server", "The server's text", in.Server}, {"incoming", "The arriving file", in.Incoming},
	} {
		b, err := usfm.Parse(f.text)
		if err != nil {
			e := bad("unreadable", "%s cannot be read: %s.", f.name, err)
			e.Details = map[string]any{"field": f.field}
			return 0, nil, e
		}
		books[i] = b
	}
	res := merge.Merge(books[0], books[1], books[2])
	b, open, err := merge.Settle(res, in.Decisions)
	if err != nil {
		return 0, nil, bad("bad_decision", "Not merged: %s.", err)
	}
	lost, gone := merge.Overwritten(books[0], books[1], books[2])
	rows := []merge.Row{}
	unchanged := 0
	for _, x := range res.Rows {
		if x.Kind == merge.Unchanged {
			unchanged++
		} else {
			rows = append(rows, x)
		}
	}
	return 200, map[string]any{"rows": rows, "unchanged": unchanged, "open": open, "merged": b.String(),
		"lost_if_last_upload_wins": lost, "gone_if_last_upload_wins": gone}, nil
}
