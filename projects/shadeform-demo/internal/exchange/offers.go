package exchange

import (
	"fmt"
	"sort"
)

type OfferFilter struct {
	GPU          string
	Region       string
	Interconnect string
	Provider     string
	Availability string
	MinCount     int
	MaxPrice     float64
	Sort         string
}

func (s *Store) ListOffers(f OfferFilter) []Offer {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := []Offer{}
	for _, o := range s.Offers {
		if f.GPU != "" && o.GPU != f.GPU {
			continue
		}
		if f.Region != "" && o.Region != f.Region {
			continue
		}
		if f.Interconnect != "" && o.Interconnect != f.Interconnect {
			continue
		}
		if f.Provider != "" && o.ProviderID != f.Provider {
			continue
		}
		if f.Availability != "" && o.Availability != f.Availability {
			continue
		}
		if f.MinCount > 0 && o.Count < f.MinCount {
			continue
		}
		if f.MaxPrice > 0 && o.PriceHr > f.MaxPrice {
			continue
		}
		out = append(out, *o)
	}
	less := func(a, b Offer) bool { return a.PriceHr < b.PriceHr }
	switch f.Sort {
	case "price_desc":
		less = func(a, b Offer) bool { return a.PriceHr > b.PriceHr }
	case "count":
		less = func(a, b Offer) bool { return a.Count > b.Count }
	case "stock":
		less = func(a, b Offer) bool { return a.Stock > b.Stock }
	case "gpu":
		less = func(a, b Offer) bool { return a.GPU < b.GPU }
	}
	sort.SliceStable(out, func(i, j int) bool {
		if less(out[i], out[j]) {
			return true
		}
		if less(out[j], out[i]) {
			return false
		}
		return out[i].ID < out[j].ID
	})
	return out
}

type FitRequest struct {
	GPU          string `json:"gpu"`
	Region       string `json:"region"`
	Interconnect string `json:"interconnect"`
	GPUs         int    `json:"gpus"`
}

type Fit struct {
	Offer       Offer   `json:"offer"`
	Nodes       int     `json:"nodes"`
	TotalGPUs   int     `json:"total_gpus"`
	Wasted      int     `json:"wasted_gpus"`
	HourlyTotal float64 `json:"hourly_total"`
}

func (s *Store) Fits(req FitRequest) ([]Fit, error) {
	if req.GPUs < 1 {
		return nil, invalid("gpus must be at least 1")
	}
	if req.GPU == "" {
		return nil, invalid("choose a GPU type")
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	out := []Fit{}
	for _, o := range s.Offers {
		if o.GPU != req.GPU || o.Stock < 1 {
			continue
		}
		if req.Region != "" && o.Region != req.Region {
			continue
		}
		if req.Interconnect != "" && o.Interconnect != req.Interconnect {
			continue
		}
		nodes := (req.GPUs + o.Count - 1) / o.Count
		if nodes > o.Stock {
			continue
		}
		total := nodes * o.Count
		out = append(out, Fit{Offer: *o, Nodes: nodes, TotalGPUs: total, Wasted: total - req.GPUs, HourlyTotal: round2(float64(total) * o.PriceHr)})
	}
	sort.SliceStable(out, func(i, j int) bool {
		a, b := out[i], out[j]
		if a.HourlyTotal != b.HourlyTotal {
			return a.HourlyTotal < b.HourlyTotal
		}
		if a.Wasted != b.Wasted {
			return a.Wasted < b.Wasted
		}
		return a.Offer.ID < b.Offer.ID
	})
	return out, nil
}

func (s *Store) addListing(providerID, gpu string, count int, region, ic string, price float64, source string) *Listing {
	s.listSeq++
	s.offerSeq++
	lid := fmt.Sprintf("lst_%04d", s.listSeq)
	o := &Offer{
		ID: fmt.Sprintf("off_%02d", s.offerSeq), ProviderID: providerID, GPU: gpu, Count: count, Region: region,
		PriceHr: price, Stock: 1, Interconnect: ic, ListingID: lid,
	}
	o.Provider = s.provider(providerID).Name
	s.refresh(o)
	s.Offers = append(s.Offers, o)
	l := &Listing{ID: lid, ProviderID: providerID, GPU: gpu, Count: count, Region: region, Interconnect: ic, PriceHr: price, OfferID: o.ID, Source: source, Active: true}
	s.Listings = append(s.Listings, l)
	return l
}

type ListingRequest struct {
	GPU          string  `json:"gpu"`
	Count        int     `json:"count"`
	Region       string  `json:"region"`
	Interconnect string  `json:"interconnect"`
	PriceHr      float64 `json:"price_per_gpu_hr"`
}

func (s *Store) ListCapacity(providerID string, r ListingRequest) (Listing, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	p := s.provider(providerID)
	if p == nil || p.Hidden {
		return Listing{}, fmt.Errorf("%w: provider %q", ErrNotFound, providerID)
	}
	if r.GPU == "" || r.Count < 1 || r.PriceHr <= 0 {
		return Listing{}, invalid("a listing needs a GPU type, a count and a price")
	}
	ok := false
	for _, rg := range p.Regions {
		ok = ok || rg == r.Region
	}
	if !ok {
		return Listing{}, invalid("%s does not operate in %q (regions: %v)", p.Name, r.Region, p.Regions)
	}
	if r.Interconnect == "" {
		r.Interconnect = "PCIe"
	}
	return *s.addListing(providerID, r.GPU, r.Count, r.Region, r.Interconnect, round2(r.PriceHr), "provider"), nil
}

func (s *Store) ListListings() []Listing {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := []Listing{}
	for _, l := range s.Listings {
		out = append(out, *l)
	}
	return out
}

type RecallResult struct {
	Listing   Listing  `json:"listing"`
	Preempted []string `json:"preempted_instances"`
}

func (s *Store) Recall(listingID string) (RecallResult, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.recall(listingID)
}

func (s *Store) recall(listingID string) (RecallResult, error) {
	var l *Listing
	for _, c := range s.Listings {
		if c.ID == listingID {
			l = c
		}
	}
	if l == nil {
		return RecallResult{}, fmt.Errorf("%w: listing %q", ErrNotFound, listingID)
	}
	if !l.Active {
		return RecallResult{}, invalid("listing %s is already recalled", l.ID)
	}
	l.Active = false
	kept := s.Offers[:0]
	for _, o := range s.Offers {
		if o.ID != l.OfferID {
			kept = append(kept, o)
		}
	}
	s.Offers = kept
	res := RecallResult{Listing: *l, Preempted: []string{}}
	for _, in := range s.Instances {
		if in.OfferID == l.OfferID && in.State == StateRunning {
			in.State = StatePreempted
			in.PreemptedWhy = "capacity recalled by the provider"
			in.Events = append(in.Events, Event{State: StatePreempted, AtMS: in.Events[len(in.Events)-1].AtMS + 1500, Note: "provider recalled the idle capacity; 30s notice, then reclaimed"})
			res.Preempted = append(res.Preempted, in.ID)
		}
	}
	for _, c := range s.Clusters {
		if c.ListingID == l.ID {
			c.ListingID = ""
		}
	}
	return res, nil
}

func (s *Store) Fleet() []Cluster {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := []Cluster{}
	for _, c := range s.Clusters {
		out = append(out, *c)
	}
	return out
}

func (s *Store) cluster(id string) *Cluster {
	for _, c := range s.Clusters {
		if c.ID == id {
			return c
		}
	}
	return nil
}

func (s *Store) SellIdle(clusterID string) (Cluster, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	c := s.cluster(clusterID)
	if c == nil {
		return Cluster{}, fmt.Errorf("%w: cluster %q", ErrNotFound, clusterID)
	}
	if c.Restricted {
		return Cluster{}, invalid("%s holds restricted data and may not be rented out", c.Name)
	}
	if c.ListingID != "" {
		return Cluster{}, invalid("%s idle GPUs are already listed", c.Name)
	}
	if c.Idle < 1 {
		return Cluster{}, invalid("%s has no idle GPUs", c.Name)
	}
	l := s.addListing("myfleet", c.GPU, c.Idle, c.Region, "PCIe", c.AskPrice, "fleet")
	c.ListingID = l.ID
	return *c, nil
}

func (s *Store) RecallIdle(clusterID string) (Cluster, RecallResult, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	c := s.cluster(clusterID)
	if c == nil {
		return Cluster{}, RecallResult{}, fmt.Errorf("%w: cluster %q", ErrNotFound, clusterID)
	}
	if c.ListingID == "" {
		return Cluster{}, RecallResult{}, invalid("%s has nothing listed", c.Name)
	}
	res, err := s.recall(c.ListingID)
	if err != nil {
		return Cluster{}, RecallResult{}, err
	}
	c.Earned = round2(c.Earned + float64(len(res.Preempted))*float64(c.Idle)*c.AskPrice*2)
	return *c, res, nil
}
