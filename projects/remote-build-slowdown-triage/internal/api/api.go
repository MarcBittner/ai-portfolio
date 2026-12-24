// Package api serves the analysis and the built front end. It keeps nothing: every request
// is parsed from the upload stream, answered and dropped.
package api

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"sync"
	"time"

	"remote-build-slowdown-triage/internal/execlog"
	"remote-build-slowdown-triage/internal/sample"
	"remote-build-slowdown-triage/internal/triage"
)

const (
	maxLog  = 16 << 20
	maxBody = 2*maxLog + 1<<16
	atOnce  = 2 // analyses held in memory together
)

type problem struct {
	Error    string `json:"error"`
	Code     string `json:"code"`
	File     string `json:"file,omitempty"`
	Complete int    `json:"complete,omitempty"`
}

func send(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

type parsed struct {
	spawns []*execlog.Spawn
	err    error
}

func New(webDir string) http.Handler {
	slots := make(chan struct{}, atOnce)
	samples := sync.OnceValue(func() map[string][]byte {
		return map[string][]byte{"baseline.json": sample.Baseline(), "slow.json": sample.Slow()}
	})
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		send(w, 200, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/sample/{name}", func(w http.ResponseWriter, r *http.Request) {
		b, ok := samples()[r.PathValue("name")]
		if !ok {
			send(w, 404, problem{Error: "no such sample", Code: "missing"})
			return
		}
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write(b)
	})
	mux.HandleFunc("POST /api/analyze", func(w http.ResponseWriter, r *http.Request) {
		select {
		case slots <- struct{}{}:
			defer func() { <-slots }()
		case <-time.After(30 * time.Second):
			send(w, 429, problem{Error: "other analyses are running; try again in a moment", Code: "busy"})
			return
		}
		analyze(w, r)
	})
	mux.HandleFunc("/api/", func(w http.ResponseWriter, _ *http.Request) {
		send(w, 404, problem{Error: "no such address", Code: "missing"})
	})
	if webDir != "" {
		files := http.FileServer(http.Dir(webDir))
		mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
			if _, err := os.Stat(filepath.Join(webDir, filepath.Clean("/"+r.URL.Path))); err != nil {
				http.ServeFile(w, r, filepath.Join(webDir, "index.html"))
				return
			}
			files.ServeHTTP(w, r)
		})
	}
	return mux
}

func analyze(w http.ResponseWriter, r *http.Request) {
	tooBig := func() {
		send(w, 413, problem{Error: fmt.Sprintf("each log may be at most %d MB in this demo", maxLog>>20), Code: "too-big"})
	}
	r.Body = http.MaxBytesReader(w, r.Body, maxBody)
	mr, err := r.MultipartReader()
	if err != nil {
		send(w, 400, problem{Error: "send the two logs as a multipart form with fields baseline and slow", Code: "form"})
		return
	}
	logs := map[string]parsed{}
	partial := false
	for {
		part, err := mr.NextPart()
		if errors.Is(err, io.EOF) {
			break
		}
		if err != nil {
			var limit *http.MaxBytesError
			if errors.As(err, &limit) {
				tooBig()
				return
			}
			send(w, 400, problem{Error: "the upload did not arrive whole; send it again", Code: "form"})
			return
		}
		switch name := part.FormName(); name {
		case "allowPartial":
			b, _ := io.ReadAll(io.LimitReader(part, 8))
			partial = string(b) == "true"
		case "baseline", "slow":
			body := http.MaxBytesReader(nil, part, maxLog)
			spawns, err := execlog.Parse(body)
			// The parser may stop early, so drain to learn whether the log was over the limit.
			_, drain := io.Copy(io.Discard, body)
			var limit *http.MaxBytesError
			if errors.As(drain, &limit) {
				tooBig()
				return
			}
			logs[name] = parsed{spawns, err}
		}
	}
	warnings := []string{}
	cut := map[string]bool{}
	for _, name := range []string{"baseline", "slow"} {
		l, ok := logs[name]
		if !ok {
			send(w, 400, problem{Error: "the " + name + " log is missing", Code: "form", File: name})
			return
		}
		if l.err == nil {
			continue
		}
		var te *execlog.TruncatedError
		if !errors.As(l.err, &te) {
			send(w, 422, problem{Error: name + " log: " + l.err.Error(), Code: "format", File: name})
			return
		}
		if !partial || len(te.Spawns) == 0 {
			send(w, 422, problem{Error: name + " log: " + te.Error(), Code: "truncated", File: name, Complete: len(te.Spawns)})
			return
		}
		cut[name] = true
		logs[name] = parsed{spawns: te.Spawns}
		warnings = append(warnings, fmt.Sprintf(
			"The %s log is cut off: only its first %d complete actions were read, and the comparison covers only those. Causes after the break are not counted.", name, len(te.Spawns)))
	}
	base, slow := logs["baseline"].spawns, logs["slow"].spawns
	if cut["slow"] {
		base = triage.Within(base, slow)
	}
	if cut["baseline"] {
		slow = triage.Within(slow, base)
	}
	result, err := triage.Analyze(base, slow)
	if err != nil {
		send(w, 422, problem{Error: err.Error(), Code: "incomparable"})
		return
	}
	if len(cut) > 0 {
		result.Confidence = "partial"
		result.Headline = "Partial log. " + result.Headline
		result.Reply = "DRAFT FROM A CUT-OFF LOG, do not send before reading the full one.\n\n" + result.Reply
		result.Warnings = append(warnings, result.Warnings...)
	}
	send(w, 200, result)
}
