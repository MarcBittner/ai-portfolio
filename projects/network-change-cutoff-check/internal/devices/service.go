// Package devices is the small service that holds what the devices hold, one copy per space.
package devices

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"sort"
	"sync"

	"cutoffcheck/internal/netmodel"
)

var (
	ErrNotFound = errors.New("no such object on the device")
	ErrChanged  = errors.New("the devices changed after the plan was made")
	ErrBusy     = errors.New("another change is being applied")
	ErrLocked   = errors.New("the devices are locked by a change in progress")
	ErrBroken   = errors.New("the connection to the device broke")
)

const SessionHeader = "X-Netlab-Session"

type space struct {
	objects  map[string]netmodel.Object
	revision int
	session  string
	// failAfter is the number of writes still accepted; negative means no limit.
	failAfter int
}

type Service struct {
	mu     sync.Mutex
	spaces map[string]*space
}

type Listing struct {
	Revision int               `json:"revision"`
	Objects  []netmodel.Object `json:"objects"`
}

func New() *Service { return &Service{spaces: map[string]*space{}} }

func (s *Service) space(name string) *space {
	x := s.spaces[name]
	if x == nil {
		x = &space{objects: map[string]netmodel.Object{}, failAfter: -1}
		s.spaces[name] = x
	}
	return x
}

func (s *Service) List(name string) Listing {
	s.mu.Lock()
	defer s.mu.Unlock()
	x := s.space(name)
	l := Listing{Revision: x.revision, Objects: []netmodel.Object{}}
	for _, o := range x.objects {
		l.Objects = append(l.Objects, o)
	}
	sort.Slice(l.Objects, func(i, j int) bool { return l.Objects[i].Key() < l.Objects[j].Key() })
	return l
}

func (s *Service) Get(name, kind, device, object string) (netmodel.Object, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	o, ok := s.space(name).objects[netmodel.Object{Kind: kind, Device: device, Name: object}.Key()]
	if !ok {
		return o, ErrNotFound
	}
	return o, nil
}

func (s *Service) writable(x *space, session string) error {
	if x.session != session {
		return ErrLocked
	}
	if x.failAfter == 0 {
		return ErrBroken
	}
	if x.failAfter > 0 {
		x.failAfter--
	}
	return nil
}

// Put creates or replaces one object. The body must be a whole object of its kind.
func (s *Service) Put(name, session string, o netmodel.Object) error {
	var check netmodel.Config
	if err := check.Add(o.Kind, o.Body); err != nil {
		return err
	}
	var id struct{ Device, Name string }
	if err := json.Unmarshal(o.Body, &id); err != nil || id.Device != o.Device || id.Name != o.Name {
		return fmt.Errorf("the body does not describe %s", o.Key())
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	x := s.space(name)
	if err := s.writable(x, session); err != nil {
		return err
	}
	x.objects[o.Key()] = o
	x.revision++
	return nil
}

func (s *Service) Delete(name, session, kind, device, object string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	x := s.space(name)
	key := netmodel.Object{Kind: kind, Device: device, Name: object}.Key()
	if _, ok := x.objects[key]; !ok {
		return ErrNotFound
	}
	if err := s.writable(x, session); err != nil {
		return err
	}
	delete(x.objects, key)
	x.revision++
	return nil
}

// Open locks the devices for one change, and refuses if they are not as the plan saw them.
func (s *Service) Open(name string, revision int) (string, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	x := s.space(name)
	if x.session != "" {
		return "", ErrBusy
	}
	if x.revision != revision {
		return "", ErrChanged
	}
	b := make([]byte, 12)
	if _, err := rand.Read(b); err != nil {
		return "", err
	}
	x.session = hex.EncodeToString(b)
	return x.session, nil
}

func (s *Service) Close(name, session string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if x := s.space(name); x.session == session {
		x.session = ""
	}
}

// BreakAfter makes every write after the next n fail, to rehearse an apply that breaks off.
func (s *Service) BreakAfter(name string, n int) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.space(name).failAfter = n
}

func (s *Service) Clone(from, to string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	src := s.space(from)
	dst := &space{objects: map[string]netmodel.Object{}, revision: src.revision, failAfter: -1}
	for k, v := range src.objects {
		dst.objects[k] = v
	}
	s.spaces[to] = dst
}

func (s *Service) Drop(name string) {
	s.mu.Lock()
	defer s.mu.Unlock()
	delete(s.spaces, name)
}

func status(err error) int {
	switch {
	case errors.Is(err, ErrNotFound):
		return http.StatusNotFound
	case errors.Is(err, ErrChanged), errors.Is(err, ErrBusy), errors.Is(err, ErrLocked):
		return http.StatusConflict
	case errors.Is(err, ErrBroken):
		return http.StatusFailedDependency
	}
	return http.StatusUnprocessableEntity
}

func reply(w http.ResponseWriter, v any, err error) {
	w.Header().Set("Content-Type", "application/json")
	if err != nil {
		w.WriteHeader(status(err))
		v = map[string]string{"error": err.Error()}
	}
	_ = json.NewEncoder(w).Encode(v)
}

// Handler serves the devices over HTTP. It is meant for the loopback interface or a lab.
func (s *Service) Handler() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /v1/{space}", func(w http.ResponseWriter, r *http.Request) {
		reply(w, s.List(r.PathValue("space")), nil)
	})
	mux.HandleFunc("GET /v1/{space}/{kind}/{device}/{name}", func(w http.ResponseWriter, r *http.Request) {
		o, err := s.Get(r.PathValue("space"), r.PathValue("kind"), r.PathValue("device"), r.PathValue("name"))
		reply(w, o, err)
	})
	mux.HandleFunc("PUT /v1/{space}/{kind}/{device}/{name}", func(w http.ResponseWriter, r *http.Request) {
		body, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 4096))
		o := netmodel.Object{Kind: r.PathValue("kind"), Device: r.PathValue("device"), Name: r.PathValue("name"), Body: body}
		if err == nil {
			err = s.Put(r.PathValue("space"), r.Header.Get(SessionHeader), o)
		}
		reply(w, o, err)
	})
	mux.HandleFunc("DELETE /v1/{space}/{kind}/{device}/{name}", func(w http.ResponseWriter, r *http.Request) {
		err := s.Delete(r.PathValue("space"), r.Header.Get(SessionHeader), r.PathValue("kind"), r.PathValue("device"), r.PathValue("name"))
		reply(w, map[string]bool{"deleted": err == nil}, err)
	})
	mux.HandleFunc("POST /v1/{space}/session", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Revision int }
		err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 256)).Decode(&in)
		token := ""
		if err == nil {
			token, err = s.Open(r.PathValue("space"), in.Revision)
		}
		reply(w, map[string]string{"token": token}, err)
	})
	mux.HandleFunc("DELETE /v1/{space}/session", func(w http.ResponseWriter, r *http.Request) {
		s.Close(r.PathValue("space"), r.Header.Get(SessionHeader))
		reply(w, map[string]bool{"closed": true}, nil)
	})
	return mux
}
