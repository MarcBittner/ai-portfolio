package main

import (
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"slices"
	"strings"
	"sync"
)

const (
	TypeDelete = "delete"
	TypeSale   = "sale"
	TypeCopy   = "copy"

	StatusDone    = "complete"
	StatusWaiting = "waiting"

	maxRequests = 40
)

var (
	ErrBadRequest = errors.New("unknown owner, vehicle or request type")
	ErrOpen       = errors.New("this request is already open: retry it instead")
	ErrNotFound   = errors.New("no such request or store")
	ErrFull       = errors.New("demo is full: press Reset sample data")
)

type Step struct {
	Store  string `json:"store"`
	Action string `json:"action"`
	State  string `json:"state"`
	Detail string `json:"detail"`
}

type Request struct {
	ID      int                 `json:"id"`
	Type    string              `json:"type"`
	Owner   string              `json:"owner"`
	VIN     string              `json:"vin"`
	Status  string              `json:"status"`
	Steps   []Step              `json:"steps"`
	Export  map[string][]string `json:"export,omitempty"`
	Receipt string              `json:"receipt,omitempty"`
}

type Service struct {
	mu       sync.Mutex
	stores   []*Store
	keys     map[keyID][]byte
	requests []*Request
	audit    []string
}

func NewService() *Service {
	s := &Service{}
	s.reset()
	return s
}

// A sale covers one owner on one vehicle; deletion and copy cover everything the owner has.
func (r *Request) covers(rec Record) bool {
	return rec.Owner == r.Owner && (r.Type != TypeSale || rec.VIN == r.VIN)
}

func count(st *Store, r *Request) (n int) {
	for _, rec := range st.Records {
		if r.covers(rec) {
			n++
		}
	}
	return n
}

func (s *Service) Create(typ, owner, vin string) (Request, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if !slices.Contains(vehicles[owner], vin) || (typ != TypeDelete && typ != TypeSale && typ != TypeCopy) {
		return Request{}, ErrBadRequest
	}
	for _, r := range s.requests {
		if r.Status == StatusWaiting && r.Owner == owner && r.Type == typ {
			return Request{}, ErrOpen
		}
	}
	if len(s.requests) >= maxRequests {
		return Request{}, ErrFull
	}
	r := &Request{ID: len(s.requests) + 1, Type: typ, Owner: owner, VIN: vin}
	for _, st := range s.stores {
		action := st.OnErase
		if typ == TypeCopy {
			action = "export"
		}
		r.Steps = append(r.Steps, Step{Store: st.Name, Action: action, State: "pending"})
	}
	if typ == TypeCopy {
		r.Export = map[string][]string{}
	}
	s.requests = append(s.requests, r)
	s.log("request %d opened: %s for %s", r.ID, typ, owner)
	s.run(r)
	return *r, nil
}

func (s *Service) Retry(id int) (Request, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if id < 1 || id > len(s.requests) {
		return Request{}, ErrNotFound
	}
	r := s.requests[id-1]
	if r.Status == StatusWaiting {
		s.run(r)
	}
	return *r, nil
}

// Keys are destroyed only after every other store has verified, so a request that stalls stays recoverable.
func (s *Service) run(r *Request) {
	r.Steps = slices.Clone(r.Steps)
	verified := true
	for _, shredPass := range []bool{false, true} {
		for i, st := range s.stores {
			step := &r.Steps[i]
			if (step.Action == Shred) != shredPass || step.State == "verified" {
				continue
			}
			if shredPass && !verified {
				step.State, step.Detail = "held", "key is kept until every other store is verified"
				continue
			}
			s.apply(st, r, step)
			if step.State != "verified" {
				verified = false
			}
			s.log("request %d: %s %s %s", r.ID, st.Name, step.Action, step.State)
		}
	}
	if !verified {
		r.Status = StatusWaiting
		return
	}
	r.Status = StatusDone
	var b strings.Builder
	fmt.Fprintf(&b, "%d|%s|%s|%s", r.ID, r.Type, r.Owner, r.VIN)
	for _, st := range r.Steps {
		fmt.Fprintf(&b, "|%s:%s:%s", st.Store, st.Action, st.Detail)
	}
	sum := sha256.Sum256([]byte(b.String()))
	r.Receipt = hex.EncodeToString(sum[:])
	s.log("request %d complete, receipt %s", r.ID, r.Receipt[:12])
}

func (s *Service) apply(st *Store, r *Request, step *Step) {
	if st.Fault == FaultOffline {
		step.State, step.Detail = "failed", "store did not answer"
		return
	}
	n := count(st, r)
	switch step.Action {
	case "export":
		var out []string
		for _, rec := range st.Records {
			if !r.covers(rec) {
				continue
			}
			if text, err := s.open(rec); err == nil {
				out = append(out, text)
			}
		}
		if len(out) > 0 {
			r.Export[st.Name] = out
		}
		step.State, step.Detail = "verified", fmt.Sprintf("records read: %d", len(out))
		return
	case Delete:
		if st.Fault != FaultKeeps {
			st.Records = slices.DeleteFunc(st.Records, r.covers)
		}
	case Deidentify:
		if st.Fault != FaultKeeps {
			anon := fmt.Sprintf("anon-%d", r.ID)
			for i := range st.Records {
				if r.covers(st.Records[i]) {
					st.Records[i].Owner, st.Records[i].VIN = anon, ""
				}
			}
		}
	case Shred:
		if st.Fault != FaultKeeps {
			for k := range s.keys {
				if r.covers(Record{Owner: k.Owner, VIN: k.VIN}) {
					delete(s.keys, k)
				}
			}
		}
	}

	// Verification reads the store again; the reply to the delete call is not trusted.
	left := count(st, r)
	if step.Action == Shred {
		left = 0
		for _, rec := range st.Records {
			if r.covers(rec) {
				if _, err := s.open(rec); err == nil {
					left++
				}
			}
		}
	}
	if left > 0 {
		step.State, step.Detail = "failed", fmt.Sprintf("store said done, but records still readable: %d", left)
		return
	}
	step.State = "verified"
	if n == 0 {
		step.Detail = "nothing held for this request"
		return
	}
	switch step.Action {
	case Delete:
		step.Detail = fmt.Sprintf("%d deleted, 0 found on re-read", n)
	case Deidentify:
		step.Detail = fmt.Sprintf("%d kept for %s, owner and VIN removed", n, st.KeepReason)
	case Shred:
		step.Detail = fmt.Sprintf("key destroyed, copies now unreadable: %d", n)
	}
}

func (s *Service) SetFault(store, mode string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if mode != FaultNone && mode != FaultOffline && mode != FaultKeeps {
		return ErrBadRequest
	}
	for _, st := range s.stores {
		if st.Name == store {
			st.Fault = mode
			s.log("%s set to %s", store, mode)
			return nil
		}
	}
	return ErrNotFound
}

func (s *Service) Reset() {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.reset()
}

func (s *Service) log(format string, a ...any) {
	s.audit = append(s.audit, fmt.Sprintf(format, a...))
	if len(s.audit) > 200 {
		s.audit = s.audit[len(s.audit)-200:]
	}
}

type StoreView struct {
	Store
	Readable map[string]int `json:"readable"`
	Findings []Finding      `json:"findings"`
}

type State struct {
	Owners   []Owner             `json:"owners"`
	Vehicles map[string][]string `json:"vehicles"`
	Stores   []StoreView         `json:"stores"`
	Requests []Request           `json:"requests"`
	Audit    []string            `json:"audit"`
}

func (s *Service) State() State {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := State{Owners: owners, Vehicles: vehicles, Requests: []Request{}, Audit: slices.Clone(s.audit)}
	for _, st := range s.stores {
		v := StoreView{Store: *st, Readable: map[string]int{}, Findings: Review(st.Spec)}
		for _, o := range owners {
			v.Readable[o.ID] = 0
		}
		for _, rec := range st.Records {
			if _, known := v.Readable[rec.Owner]; !known {
				continue
			}
			if _, err := s.open(rec); err == nil {
				v.Readable[rec.Owner]++
			}
		}
		out.Stores = append(out.Stores, v)
	}
	for i := len(s.requests) - 1; i >= 0; i-- {
		out.Requests = append(out.Requests, *s.requests[i])
	}
	return out
}
