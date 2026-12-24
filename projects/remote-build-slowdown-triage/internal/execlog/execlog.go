// Package execlog reads Bazel's --execution_log_json_file: one SpawnExec object after another.
package execlog

import (
	"bufio"
	"bytes"
	"cmp"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"path"
	"strconv"
	"strings"
	"time"
)

const (
	MaxSpawns = 20000
	maxFiles  = 600000
)

type Spawn struct {
	Label, Mnemonic     string
	Args                []string
	Env, Props          map[string]string
	Inputs, Outputs     map[string]string // path -> content hash
	Listed              []string
	Digest, Host        string
	Runner              string
	CacheHit, Cacheable bool
	ExitCode            int
	Start               time.Time
	// Phases in seconds, as Bazel measured them.
	Total, Queue, Transfer, Exec float64
	InputBytes                   int64
	HasQueue                     bool
}

// Name is how a person refers to the action.
func (s *Spawn) Name() string {
	if s.Label != "" {
		// One C++ target compiles many files; say which.
		if s.Mnemonic == "CppCompile" && len(s.Listed) > 0 {
			return s.Label + " " + s.Mnemonic + " " + path.Base(s.Listed[0])
		}
		return s.Label + " " + s.Mnemonic
	}
	if len(s.Listed) > 0 {
		return s.Listed[0] + " " + s.Mnemonic
	}
	return s.Mnemonic
}

func (s *Spawn) Pool() string {
	for _, k := range []string{"Pool", "pool"} {
		if v := s.Props[k]; v != "" {
			return v
		}
	}
	return "default"
}

// TruncatedError says how far a damaged log could be read.
type TruncatedError struct {
	Spawns []*Spawn
	Reason string
}

func (e *TruncatedError) Error() string {
	if len(e.Spawns) == 0 {
		return "no action in the log can be read: " + e.Reason
	}
	return fmt.Sprintf("the log cannot be read past action %d: %s", len(e.Spawns), e.Reason)
}

type FormatError struct{ Msg string }

func (e *FormatError) Error() string { return e.Msg }

type digest struct {
	Hash string `json:"hash"`
}

type file struct {
	Path    string  `json:"path"`
	Digest  *digest `json:"digest"`
	Symlink string  `json:"symlinkTargetPath"`
}

type pair struct {
	Name  string `json:"name"`
	Value string `json:"value"`
}

type number int64

func (n *number) UnmarshalJSON(b []byte) error {
	v, err := strconv.ParseInt(strings.Trim(string(b), `"`), 10, 64)
	if err != nil {
		return fmt.Errorf("not a whole number: %s", b)
	}
	*n = number(v)
	return nil
}

type seconds float64

func (s *seconds) UnmarshalJSON(b []byte) error {
	d, err := time.ParseDuration(strings.Trim(string(b), `"`))
	if err != nil || d < 0 || d > 7*24*time.Hour {
		return fmt.Errorf("not a duration: %.40s", b)
	}
	*s = seconds(d.Seconds())
	return nil
}

type wire struct {
	CommandArgs []string `json:"commandArgs"`
	Env         []pair   `json:"environmentVariables"`
	Platform    *struct {
		Properties []pair `json:"properties"`
	} `json:"platform"`
	Inputs          []file   `json:"inputs"`
	ListedOutputs   []string `json:"listedOutputs"`
	ActualOutputs   []file   `json:"actualOutputs"`
	Mnemonic        string   `json:"mnemonic"`
	Runner          string   `json:"runner"`
	CacheHit        bool     `json:"cacheHit"`
	ExitCode        int      `json:"exitCode"`
	Cacheable       bool     `json:"cacheable"`
	RemoteCacheable bool     `json:"remoteCacheable"`
	TargetLabel     string   `json:"targetLabel"`
	Digest          *digest  `json:"digest"`
	Host            string   `json:"executorHostname"`
	Metrics         *struct {
		Total      seconds  `json:"totalTime"`
		Network    seconds  `json:"networkTime"`
		Fetch      seconds  `json:"fetchTime"`
		Queue      *seconds `json:"queueTime"`
		Setup      seconds  `json:"setupTime"`
		Upload     seconds  `json:"uploadTime"`
		Exec       seconds  `json:"executionWallTime"`
		Retry      seconds  `json:"retryTime"`
		InputBytes number   `json:"inputBytes"`
		Start      string   `json:"startTime"`
	} `json:"metrics"`
	// Present only in a build event file, which people often upload by mistake.
	EventID json.RawMessage `json:"id"`
}

type reader struct {
	seen   map[string]string
	files  int
	spawns []*Spawn
}

func (r *reader) intern(s string) string {
	if v, ok := r.seen[s]; ok {
		return v
	}
	r.seen[s] = s
	return s
}

func (r *reader) files2map(fs []file) map[string]string {
	m := make(map[string]string, len(fs))
	for _, f := range fs {
		h := f.Symlink
		if f.Digest != nil {
			h = f.Digest.Hash
		}
		m[r.intern(f.Path)] = r.intern(h)
	}
	return m
}

func (r *reader) add(w *wire) error {
	if w.Mnemonic == "" && len(w.CommandArgs) == 0 && len(w.ListedOutputs) == 0 {
		if w.EventID != nil {
			return &FormatError{"this is a build event file (--build_event_json_file); this tool reads --execution_log_json_file"}
		}
		return &FormatError{fmt.Sprintf("entry %d has no mnemonic, command or outputs, so this is not a Bazel execution log", len(r.spawns)+1)}
	}
	r.files += len(w.Inputs) + len(w.ActualOutputs)
	if len(r.spawns) >= MaxSpawns || r.files > maxFiles {
		return &FormatError{fmt.Sprintf("log too large for this demo: the limit is %d actions and %d file entries", MaxSpawns, maxFiles)}
	}
	s := &Spawn{
		Label: r.intern(w.TargetLabel), Mnemonic: r.intern(w.Mnemonic), Runner: r.intern(w.Runner),
		Env: map[string]string{}, Props: map[string]string{},
		Inputs: r.files2map(w.Inputs), Outputs: r.files2map(w.ActualOutputs),
		CacheHit: w.CacheHit, Cacheable: w.Cacheable && w.RemoteCacheable,
		ExitCode: w.ExitCode, Host: r.intern(w.Host),
	}
	for _, a := range w.CommandArgs {
		s.Args = append(s.Args, r.intern(a))
	}
	for _, o := range w.ListedOutputs {
		s.Listed = append(s.Listed, r.intern(o))
	}
	for _, p := range w.Env {
		s.Env[r.intern(p.Name)] = r.intern(p.Value)
	}
	if w.Platform != nil {
		for _, p := range w.Platform.Properties {
			s.Props[r.intern(p.Name)] = r.intern(p.Value)
		}
	}
	if w.Digest != nil {
		s.Digest = w.Digest.Hash
	}
	if m := w.Metrics; m != nil {
		s.Exec = float64(m.Exec)
		s.Transfer = float64(m.Network + m.Fetch + m.Setup + m.Upload + m.Retry)
		if m.Queue != nil {
			s.Queue, s.HasQueue = float64(*m.Queue), true
		}
		s.Total = max(float64(m.Total), s.Queue+s.Transfer+s.Exec)
		s.InputBytes = int64(m.InputBytes)
		// A hit only cost the lookup and download, whatever else travelled with the result.
		if s.CacheHit {
			s.Total = max(float64(m.Total), s.Transfer)
			s.Queue, s.Exec, s.Transfer, s.HasQueue = 0, 0, s.Total, false
		}
		if m.Start != "" {
			t, err := time.Parse(time.RFC3339Nano, m.Start)
			if err != nil {
				return &FormatError{fmt.Sprintf("entry %d: startTime %.40q is not a timestamp", len(r.spawns)+1, m.Start)}
			}
			s.Start = t
		}
	}
	r.spawns = append(r.spawns, s)
	return nil
}

// Parse reads concatenated, line-delimited or array-wrapped SpawnExec JSON.
func Parse(in io.Reader) ([]*Spawn, error) {
	br := bufio.NewReader(in)
	head, _ := br.Peek(4)
	if bytes.Equal(head, []byte{0x28, 0xb5, 0x2f, 0xfd}) {
		return nil, &FormatError{"this is a compact execution log (zstd); rerun with --execution_log_json_file"}
	}
	first := byte(0)
	for {
		b, err := br.ReadByte()
		if err != nil {
			return nil, &FormatError{"the log is empty"}
		}
		if !strings.ContainsRune(" \t\r\n", rune(b)) {
			first = b
			_ = br.UnreadByte()
			break
		}
	}
	if first != '{' && first != '[' {
		return nil, &FormatError{"not JSON: this tool reads the file written by --execution_log_json_file"}
	}
	dec := json.NewDecoder(br)
	if first == '[' {
		if _, err := dec.Token(); err != nil {
			return nil, &FormatError{"not JSON: " + err.Error()}
		}
	}
	r := &reader{seen: map[string]string{}}
	for {
		if first == '[' && !dec.More() {
			if _, err := dec.Token(); err != nil {
				return nil, &TruncatedError{r.spawns, "the closing bracket is missing"}
			}
			break
		}
		var w wire
		err := dec.Decode(&w)
		if errors.Is(err, io.EOF) && first == '{' {
			break
		}
		if err != nil {
			reason := err.Error()
			var syntax *json.SyntaxError
			var kind *json.UnmarshalTypeError
			switch {
			case errors.Is(err, io.ErrUnexpectedEOF) || errors.Is(err, io.EOF):
				reason = "the file ends early"
			case errors.As(err, &syntax):
				reason = "the next entry is not valid JSON"
			case errors.As(err, &kind):
				reason = fmt.Sprintf("%s in the next entry has the wrong type", cmp.Or(kind.Field, "a value"))
			}
			return nil, &TruncatedError{r.spawns, reason}
		}
		if err := r.add(&w); err != nil {
			return nil, err
		}
	}
	if len(r.spawns) == 0 {
		return nil, &FormatError{"the log holds no actions"}
	}
	return r.spawns, nil
}
