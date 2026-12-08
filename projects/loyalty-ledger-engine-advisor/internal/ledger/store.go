package ledger

import (
	"os"
	"sync"
)

// Store is an append-only log. Appends go through the file; reads scan the
// mmap'ed pages, so a replay touches the page cache and copies nothing but the
// entries it decodes.
type Store struct {
	mu      sync.RWMutex
	f       *os.File
	data    []byte
	unmap   func() error
	nextID  uint64
	entries int
}

func OpenStore(path string) (*Store, error) {
	f, err := os.OpenFile(path, os.O_RDWR|os.O_CREATE|os.O_TRUNC|os.O_APPEND, 0o600)
	if err != nil {
		return nil, err
	}
	return &Store{f: f, nextID: 1, unmap: func() error { return nil }}, nil
}

func (s *Store) Close() error {
	s.mu.Lock()
	defer s.mu.Unlock()
	_ = s.unmap()
	return s.f.Close()
}

func (s *Store) remap() error {
	_ = s.unmap()
	st, err := s.f.Stat()
	if err != nil {
		return err
	}
	s.data, s.unmap, err = mapFile(s.f, st.Size())
	return err
}

// Append assigns the next id when e.ID is 0 and returns the stored entry.
func (s *Store) Append(e Entry) (Entry, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if e.ID == 0 {
		e.ID = s.nextID
	}
	if e.ID >= s.nextID {
		s.nextID = e.ID + 1
	}
	if _, err := s.f.Write(encode(e)); err != nil {
		return Entry{}, err
	}
	s.entries++
	return e, s.remap()
}

func (s *Store) Len() int {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return s.entries
}

func (s *Store) Bytes() int {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return len(s.data)
}

// Scan decodes every frame in the mapped region, verifying each checksum.
func (s *Store) Scan() ([]Entry, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	out := make([]Entry, 0, s.entries)
	for off := 0; off < len(s.data); {
		e, n, err := decode(s.data[off:])
		if err != nil {
			return nil, err
		}
		out = append(out, e)
		off += n
	}
	return out, nil
}
