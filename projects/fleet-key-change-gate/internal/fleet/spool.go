package fleet

import (
	"bufio"
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	"fleetgate/internal/ledger"
)

// Spool is a directory with one file per write. When it is full the oldest file goes and its record
// numbers are remembered as lost.
type Spool struct {
	mu       sync.Mutex
	dir      string
	limit    int64
	files    []file
	size     int64
	inflight int64 // files up to this number are being sent and are not dropped
	st       spoolState
}

type file struct {
	no   int64
	size int64
}

type spoolState struct {
	NextFile int64            `json:"next_file"`
	Heads    map[string]int64 `json:"heads"`
	// Pending losses still have to be told to the gateway. Dropped is every loss there ever was.
	Pending []ledger.Lost `json:"pending"`
	Dropped []ledger.Lost `json:"dropped"`
}

func OpenSpool(dir string, limit int64) (*Spool, error) {
	if err := os.MkdirAll(dir, 0o700); err != nil {
		return nil, err
	}
	s := &Spool{dir: dir, limit: limit, st: spoolState{NextFile: 1, Heads: map[string]int64{}}}
	if b, err := os.ReadFile(s.statePath()); err == nil {
		if err := json.Unmarshal(b, &s.st); err != nil {
			return nil, err
		}
	}
	entries, err := os.ReadDir(dir)
	if err != nil {
		return nil, err
	}
	for _, e := range entries {
		no, err := strconv.ParseInt(strings.TrimSuffix(e.Name(), ".log"), 10, 64)
		if err != nil || !strings.HasSuffix(e.Name(), ".log") {
			continue
		}
		info, err := e.Info()
		if err != nil {
			return nil, err
		}
		s.files = append(s.files, file{no, info.Size()})
		s.size += info.Size()
		s.st.NextFile = max(s.st.NextFile, no+1)
	}
	sort.Slice(s.files, func(i, j int) bool { return s.files[i].no < s.files[j].no })
	return s, nil
}

func (s *Spool) statePath() string       { return filepath.Join(s.dir, "state.json") }
func (s *Spool) path(no int64) string    { return filepath.Join(s.dir, fmt.Sprintf("%010d.log", no)) }
func (s *Spool) Limit() int64            { return s.limit }
func (s *Spool) heads() map[string]int64 { return copyOf(s.st.Heads) }
func (s *Spool) Heads() map[string]int64 { s.mu.Lock(); defer s.mu.Unlock(); return s.heads() }
func (s *Spool) Size() int64             { s.mu.Lock(); defer s.mu.Unlock(); return s.size }
func (s *Spool) Dropped() []ledger.Lost {
	s.mu.Lock()
	defer s.mu.Unlock()
	return append([]ledger.Lost{}, s.st.Dropped...)
}

func copyOf(m map[string]int64) map[string]int64 {
	out := make(map[string]int64, len(m))
	for k, v := range m {
		out[k] = v
	}
	return out
}

func (s *Spool) save() error {
	b, err := json.Marshal(s.st)
	if err != nil {
		return err
	}
	return replaceFile(s.statePath(), b)
}

func replaceFile(path string, b []byte) error {
	if err := os.WriteFile(path+".new", b, 0o600); err != nil {
		return err
	}
	return os.Rename(path+".new", path)
}

// Write numbers the records, stores them as one file and drops the oldest files if the spool is over its limit.
// make gets the next number of each stream and returns the finished lines.
func (s *Spool) Write(build func(next func(stream string) int64) [][]byte) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	lines := build(func(stream string) int64 {
		s.st.Heads[stream]++
		return s.st.Heads[stream]
	})
	body := append(bytes.Join(lines, []byte{'\n'}), '\n')
	no := s.st.NextFile
	s.st.NextFile++
	// The numbers are stored before the records: after a crash a number is missing, never used twice.
	if err := s.save(); err != nil {
		return err
	}
	if err := os.WriteFile(s.path(no), body, 0o600); err != nil {
		return err
	}
	s.files = append(s.files, file{no, int64(len(body))})
	s.size += int64(len(body))
	dropped := false
	for i := 0; s.size > s.limit && i < len(s.files)-1; {
		f := s.files[i]
		if f.no <= s.inflight {
			i++
			continue
		}
		records, err := s.read(f.no)
		if err != nil {
			return err
		}
		if err := os.Remove(s.path(f.no)); err != nil {
			return err
		}
		s.files = append(s.files[:i], s.files[i+1:]...)
		s.size -= f.size
		for _, r := range records {
			s.st.Pending = addLoss(s.st.Pending, r)
			s.st.Dropped = addLoss(s.st.Dropped, r)
		}
		dropped = true
	}
	if dropped {
		return s.save()
	}
	return nil
}

type numbered struct {
	Path string  `json:"_path"`
	Seq  int64   `json:"seq"`
	TS   float64 `json:"ts"`
}

func addLoss(l []ledger.Lost, r numbered) []ledger.Lost {
	at := time.UnixMicro(int64(r.TS * 1e6)).UTC()
	for i := range l {
		if l[i].Stream == r.Path && l[i].To == r.Seq-1 {
			l[i].To, l[i].ToTime = r.Seq, at
			return l
		}
	}
	return append(l, ledger.Lost{Stream: r.Path, Span: ledger.Span{From: r.Seq, To: r.Seq}, FromTime: at, ToTime: at})
}

func (s *Spool) read(no int64) ([]numbered, error) {
	raw, err := s.lines(no)
	if err != nil {
		return nil, err
	}
	out := make([]numbered, len(raw))
	for i := range raw {
		if err := json.Unmarshal(raw[i], &out[i]); err != nil {
			return nil, err
		}
	}
	return out, nil
}

func (s *Spool) lines(no int64) ([]json.RawMessage, error) {
	b, err := os.ReadFile(s.path(no))
	if err != nil {
		return nil, err
	}
	var out []json.RawMessage
	sc := bufio.NewScanner(bytes.NewReader(b))
	for sc.Scan() {
		if len(sc.Bytes()) > 0 {
			out = append(out, append(json.RawMessage(nil), sc.Bytes()...))
		}
	}
	return out, sc.Err()
}

// Parcel is what goes into one batch: the oldest files, the losses not yet told, and how far the sensor has written.
type Parcel struct {
	Last    int64
	Records []json.RawMessage
	Lost    []ledger.Lost
	Heads   map[string]int64
	Bytes   int64 // the whole spool
	Carried int64 // only the files in this parcel
	More    bool
}

func (s *Spool) Oldest(most int) (Parcel, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	p := Parcel{Heads: s.heads(), Bytes: s.size, Lost: append([]ledger.Lost{}, s.st.Pending...)}
	for i, f := range s.files {
		if i == most {
			p.More = true
			break
		}
		l, err := s.lines(f.no)
		if err != nil {
			return p, err
		}
		p.Records = append(p.Records, l...)
		p.Last = f.no
		p.Carried += f.size
	}
	s.inflight = p.Last
	return p, nil
}

// Done ends a try to send. Only an accepted parcel leaves the spool.
func (s *Spool) Done(p Parcel, accepted bool) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.inflight = 0
	if !accepted {
		return nil
	}
	for len(s.files) > 0 && s.files[0].no <= p.Last {
		if err := os.Remove(s.path(s.files[0].no)); err != nil {
			return err
		}
		s.size -= s.files[0].size
		s.files = s.files[1:]
	}
	if len(p.Lost) == 0 {
		return nil
	}
	s.st.Pending = remaining(s.st.Pending, p.Lost)
	return s.save()
}

// remaining keeps the losses that happened while the parcel was on its way.
func remaining(pending, told []ledger.Lost) []ledger.Lost {
	var out []ledger.Lost
	for _, x := range pending {
		for _, t := range told {
			if t.Stream == x.Stream && t.From == x.From {
				x.From = t.To + 1
			}
		}
		if x.From <= x.To {
			out = append(out, x)
		}
	}
	return out
}
