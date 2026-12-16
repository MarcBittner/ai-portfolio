package exchange

import (
	"errors"
	"fmt"
	"sort"
	"sync"
)

const (
	StateRunning   = "running"
	StateFailed    = "failed"
	StatePreempted = "preempted"
)

type Provider struct {
	ID         string   `json:"id"`
	Name       string   `json:"name"`
	Blurb      string   `json:"blurb"`
	Regions    []string `json:"regions"`
	RateLimit  int      `json:"rate_limit"`
	Used       int      `json:"used"`
	Outage     bool     `json:"outage"`
	BootMS     int      `json:"boot_ms"`
	LeadDays   int      `json:"lead_days"`
	MaxQty     int      `json:"max_block_gpus"`
	TermFactor float64  `json:"-"`
	Hidden     bool     `json:"-"`
}

type Offer struct {
	ID           string  `json:"id"`
	ProviderID   string  `json:"provider_id"`
	Provider     string  `json:"provider"`
	GPU          string  `json:"gpu"`
	Count        int     `json:"count"`
	Region       string  `json:"region"`
	PriceHr      float64 `json:"price_per_gpu_hr"`
	InstanceHr   float64 `json:"price_per_instance_hr"`
	Stock        int     `json:"stock"`
	Availability string  `json:"availability"`
	Interconnect string  `json:"interconnect"`
	ListingID    string  `json:"listing_id,omitempty"`
}

type Listing struct {
	ID           string  `json:"id"`
	ProviderID   string  `json:"provider_id"`
	GPU          string  `json:"gpu"`
	Count        int     `json:"count"`
	Region       string  `json:"region"`
	Interconnect string  `json:"interconnect"`
	PriceHr      float64 `json:"price_per_gpu_hr"`
	OfferID      string  `json:"offer_id"`
	Source       string  `json:"source"`
	Active       bool    `json:"active"`
}

type Cluster struct {
	ID         string  `json:"id"`
	Name       string  `json:"name"`
	Site       string  `json:"site"`
	GPU        string  `json:"gpu"`
	GPUs       int     `json:"gpus"`
	Idle       int     `json:"idle_gpus"`
	IdleHours  int     `json:"idle_gpu_hours_week"`
	Restricted bool    `json:"restricted_data"`
	Region     string  `json:"region"`
	AskPrice   float64 `json:"ask_price_per_gpu_hr"`
	ListingID  string  `json:"listing_id,omitempty"`
	Earned     float64 `json:"earned_usd"`
}

type Event struct {
	State string `json:"state"`
	AtMS  int    `json:"at_ms"`
	Note  string `json:"note"`
}

type Attempt struct {
	OfferID    string `json:"offer_id"`
	ProviderID string `json:"provider_id"`
	Provider   string `json:"provider"`
	Outcome    string `json:"outcome"`
	Reason     string `json:"reason,omitempty"`
}

type Instance struct {
	ID           string            `json:"id"`
	OfferID      string            `json:"offer_id"`
	ProviderID   string            `json:"provider_id"`
	Provider     string            `json:"provider"`
	GPU          string            `json:"gpu"`
	Count        int               `json:"count"`
	Region       string            `json:"region"`
	State        string            `json:"state"`
	Job          JobSpec           `json:"job"`
	Placement    string            `json:"placement"`
	Events       []Event           `json:"events"`
	Attempts     []Attempt         `json:"attempts"`
	FellBack     bool              `json:"fell_back"`
	Renders      map[string]string `json:"renders"`
	HourlyCost   float64           `json:"hourly_cost"`
	Curl         string            `json:"curl"`
	CLI          string            `json:"cli"`
	PreemptedWhy string            `json:"preempted_why,omitempty"`
}

type Store struct {
	mu        sync.Mutex
	Providers []*Provider
	Offers    []*Offer
	Listings  []*Listing
	Clusters  []*Cluster
	Instances []*Instance
	Requests  []*QuoteRequest
	seq       int
	offerSeq  int
	listSeq   int
}

var (
	ErrNotFound = errors.New("not found")
	ErrInvalid  = errors.New("invalid request")
)

func invalid(format string, a ...any) error {
	return fmt.Errorf("%w: %s", ErrInvalid, fmt.Sprintf(format, a...))
}

func NewStore() *Store {
	s := &Store{}
	s.seed()
	return s
}

func (s *Store) Reset() {
	s.mu.Lock()
	defer s.mu.Unlock()
	s.seed()
}

func (s *Store) next(prefix string) string {
	s.seq++
	return fmt.Sprintf("%s_%04d", prefix, s.seq)
}

func (s *Store) provider(id string) *Provider {
	for _, p := range s.Providers {
		if p.ID == id {
			return p
		}
	}
	return nil
}

func (s *Store) offer(id string) *Offer {
	for _, o := range s.Offers {
		if o.ID == id {
			return o
		}
	}
	return nil
}

func (s *Store) refresh(o *Offer) {
	o.InstanceHr = round2(o.PriceHr * float64(o.Count))
	switch {
	case o.ListingID != "":
		if o.Stock > 0 {
			o.Availability = "spot"
		} else {
			o.Availability = "taken"
		}
	case o.Stock == 0:
		o.Availability = "waitlist"
	case o.Stock <= 2:
		o.Availability = "limited"
	default:
		o.Availability = "available"
	}
}

func round2(v float64) float64 {
	if v < 0 {
		return -round2(-v)
	}
	return float64(int(v*100+0.5)) / 100
}

func (s *Store) ListProviders() []Provider {
	s.mu.Lock()
	defer s.mu.Unlock()
	var out []Provider
	for _, p := range s.Providers {
		if !p.Hidden {
			out = append(out, *p)
		}
	}
	return out
}

func (s *Store) SetOutage(id string, down bool) (Provider, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	p := s.provider(id)
	if p == nil || p.Hidden {
		return Provider{}, fmt.Errorf("%w: provider %q", ErrNotFound, id)
	}
	p.Outage = down
	return *p, nil
}

func (s *Store) NewRateWindow() {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, p := range s.Providers {
		p.Used = 0
	}
}

type Meta struct {
	Providers     []Provider `json:"providers"`
	GPUs          []string   `json:"gpus"`
	Regions       []string   `json:"regions"`
	Interconnects []string   `json:"interconnects"`
}

func (s *Store) Meta() Meta {
	ps := s.ListProviders()
	s.mu.Lock()
	defer s.mu.Unlock()
	g, r, ic := map[string]bool{}, map[string]bool{}, map[string]bool{}
	for _, o := range s.Offers {
		g[o.GPU], r[o.Region], ic[o.Interconnect] = true, true, true
	}
	return Meta{Providers: ps, GPUs: keys(g), Regions: keys(r), Interconnects: keys(ic)}
}

func keys(m map[string]bool) []string {
	out := make([]string, 0, len(m))
	for k := range m {
		out = append(out, k)
	}
	sort.Strings(out)
	return out
}
