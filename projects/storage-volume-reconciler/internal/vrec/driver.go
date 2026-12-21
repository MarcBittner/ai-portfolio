package vrec

import (
	"errors"
	"fmt"
	"sort"
	"sync"
)

var (
	ErrNoCapacity  = errors.New("backend capacity exhausted")
	ErrNotFound    = errors.New("volume not found")
	ErrConflict    = errors.New("volume exists with a different size")
	ErrUnsupported = errors.New("backend does not support this")
)

type Volume struct {
	Name          string   `json:"name"`
	Backend       string   `json:"backend"`
	SizeGiB       int      `json:"sizeGiB"`
	UsedGiB       float64  `json:"usedGiB"`
	ExportPath    string   `json:"exportPath"`
	ExportClients []string `json:"exportClients"`
	ExportActive  bool     `json:"exportActive"`
	QoSMBps       int      `json:"qosMBps"`
}

// Driver is the narrow surface a CSI controller needs from a storage system.
// Every call is idempotent: repeating it with the same arguments succeeds.
type Driver interface {
	Name() string
	Profile() Profile
	CapacityGiB() int
	BandwidthMBps() int
	List() []Volume
	Get(name string) (Volume, bool)
	Create(v Volume) error
	Expand(name string, sizeGiB int) error
	SetExport(name string, clients []string) error
	SetQoS(name string, mbps int) error
	Delete(name string) error
}

type Profile struct {
	Name       string  `json:"name"`
	QoS        bool    `json:"qos"`
	Overcommit float64 `json:"overcommit"`
	BaseMs     float64 `json:"baseLatencyMs"`
}

var (
	ScaleOutNAS = Profile{Name: "scale-out NAS (directory quotas, NFS exports)", QoS: false, Overcommit: 1.0, BaseMs: 4}
	FlashNFS    = Profile{Name: "all-flash NFS (thin views, per-view QoS)", QoS: true, Overcommit: 2.0, BaseMs: 1.5}
)

// Sim is an in-memory backend that enforces the rules real arrays enforce:
// reserved capacity, QoS support, grow-only quotas.
type Sim struct {
	mu     sync.Mutex
	name   string
	prof   Profile
	capGiB int
	bw     int
	vols   map[string]*Volume
}

func NewSim(name string, p Profile, capGiB, bwMBps int) *Sim {
	return &Sim{name: name, prof: p, capGiB: capGiB, bw: bwMBps, vols: map[string]*Volume{}}
}

func (s *Sim) Name() string       { return s.name }
func (s *Sim) Profile() Profile   { return s.prof }
func (s *Sim) CapacityGiB() int   { return s.capGiB }
func (s *Sim) BandwidthMBps() int { return s.bw }

func (s *Sim) reserved() int {
	n := 0
	for _, v := range s.vols {
		n += v.SizeGiB
	}
	return n
}

func (s *Sim) ReservedGiB() int {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.reserved()
}

func (s *Sim) List() []Volume {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := make([]Volume, 0, len(s.vols))
	for _, v := range s.vols {
		out = append(out, clone(*v))
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Name < out[j].Name })
	return out
}

func clone(v Volume) Volume {
	v.ExportClients = append([]string(nil), v.ExportClients...)
	return v
}

func (s *Sim) Get(name string) (Volume, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	v, ok := s.vols[name]
	if !ok {
		return Volume{}, false
	}
	return clone(*v), true
}

func (s *Sim) Create(v Volume) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if ex, ok := s.vols[v.Name]; ok {
		if ex.SizeGiB != v.SizeGiB {
			return fmt.Errorf("%w: %s is %d GiB, asked for %d", ErrConflict, v.Name, ex.SizeGiB, v.SizeGiB)
		}
		return nil
	}
	if v.QoSMBps > 0 && !s.prof.QoS {
		return fmt.Errorf("%w: %s has no QoS", ErrUnsupported, s.name)
	}
	limit := float64(s.capGiB) * s.prof.Overcommit
	if float64(s.reserved()+v.SizeGiB) > limit {
		return fmt.Errorf("%w: %s has %d of %.0f GiB reserved, %d more asked", ErrNoCapacity, s.name, s.reserved(), limit, v.SizeGiB)
	}
	n := clone(v)
	n.Backend = s.name
	n.ExportPath = "/exports/" + v.Name
	n.ExportActive = true
	n.UsedGiB = float64(v.SizeGiB) * 0.35
	s.vols[v.Name] = &n
	return nil
}

func (s *Sim) Expand(name string, sizeGiB int) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	v, ok := s.vols[name]
	if !ok {
		return ErrNotFound
	}
	if sizeGiB < v.SizeGiB {
		return fmt.Errorf("%w: quotas only grow (%d to %d GiB)", ErrUnsupported, v.SizeGiB, sizeGiB)
	}
	extra := sizeGiB - v.SizeGiB
	if float64(s.reserved()+extra) > float64(s.capGiB)*s.prof.Overcommit {
		return fmt.Errorf("%w: %s cannot grow %s by %d GiB", ErrNoCapacity, s.name, name, extra)
	}
	v.SizeGiB = sizeGiB
	return nil
}

func (s *Sim) SetExport(name string, clients []string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	v, ok := s.vols[name]
	if !ok {
		return ErrNotFound
	}
	v.ExportClients = append([]string(nil), clients...)
	v.ExportActive = true
	return nil
}

func (s *Sim) SetQoS(name string, mbps int) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	v, ok := s.vols[name]
	if !ok {
		return ErrNotFound
	}
	if !s.prof.QoS {
		return fmt.Errorf("%w: %s has no QoS", ErrUnsupported, s.name)
	}
	v.QoSMBps = mbps
	return nil
}

func (s *Sim) Delete(name string) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	delete(s.vols, name)
	return nil
}

// Out-of-band changes: what an operator or another tool does behind the controller's back.

func (s *Sim) DropExport(name string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	v, ok := s.vols[name]
	if ok {
		v.ExportActive = false
	}
	return ok
}

func (s *Sim) ForceSize(name string, gib int) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	v, ok := s.vols[name]
	if ok {
		v.SizeGiB = gib
	}
	return ok
}

func (s *Sim) SetUsed(name string, gib float64) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	v, ok := s.vols[name]
	if ok {
		v.UsedGiB = gib
	}
	return ok
}

func (s *Sim) AddOrphan(name string, gib int) {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.vols[name] = &Volume{Name: name, Backend: s.name, SizeGiB: gib, UsedGiB: 1, ExportPath: "/exports/" + name, ExportActive: true}
}
