package exchange

import (
	"fmt"
	"sort"
	"strings"
	"sync"
)

type QuoteInput struct {
	GPU          string `json:"gpu"`
	Interconnect string `json:"interconnect"`
	Quantity     int    `json:"quantity"`
	Region       string `json:"region"`
	TermMonths   int    `json:"term_months"`
}

type Quote struct {
	ProviderID   string  `json:"provider_id"`
	Provider     string  `json:"provider"`
	PriceHr      float64 `json:"price_per_gpu_hr"`
	OnDemandHr   float64 `json:"on_demand_per_gpu_hr"`
	SavingsPct   float64 `json:"savings_pct"`
	MonthlyTotal float64 `json:"monthly_total"`
	CommitTotal  float64 `json:"commitment_total"`
	LeadDays     int     `json:"lead_days"`
	Interconnect string  `json:"interconnect"`
}

type Decline struct {
	ProviderID string `json:"provider_id"`
	Provider   string `json:"provider"`
	Reason     string `json:"reason"`
}

type QuoteRequest struct {
	ID       string       `json:"id"`
	Input    QuoteInput   `json:"input"`
	Quotes   []Quote      `json:"quotes"`
	Declines []Decline    `json:"declines"`
	Best     string       `json:"best_provider_id"`
	Accepted string       `json:"accepted_provider_id"`
	Fanout   int          `json:"providers_asked"`
}

type Scenario struct {
	Name  string     `json:"name"`
	Story string     `json:"story"`
	Input QuoteInput `json:"input"`
}

func Scenarios() []Scenario {
	return []Scenario{
		{"Training block, US East", "64 H100 on InfiniBand for a year. Two providers can; one only has Ethernet there.", QuoteInput{"H100 SXM", "InfiniBand", 64, "us-east", 12}},
		{"Inference fleet, EU", "32 H100 for two years in eu-west. Three comparable quotes with different lead times.", QuoteInput{"H100 SXM", "InfiniBand", 32, "eu-west", 24}},
		{"Frontier cluster, US West", "256 B200 for three years. Most providers cannot hold a block that size.", QuoteInput{"B200", "InfiniBand", 256, "us-west", 36}},
	}
}

type providerView struct {
	p      Provider
	offers []Offer
}

func (s *Store) RequestQuotes(in QuoteInput) (QuoteRequest, error) {
	if in.TermMonths < 12 {
		return QuoteRequest{}, invalid("reserved commitments need a term of at least 12 months")
	}
	if in.TermMonths > 60 {
		return QuoteRequest{}, invalid("terms above 60 months are not quoted")
	}
	if in.Quantity < 1 {
		return QuoteRequest{}, invalid("quantity must be at least 1 GPU")
	}
	if in.GPU == "" || in.Region == "" {
		return QuoteRequest{}, invalid("a request needs a GPU type and a location")
	}
	s.mu.Lock()
	var views []providerView
	for _, p := range s.Providers {
		if p.Hidden {
			continue
		}
		v := providerView{p: *p}
		for _, o := range s.Offers {
			if o.ProviderID == p.ID && o.ListingID == "" {
				v.offers = append(v.offers, *o)
			}
		}
		views = append(views, v)
	}
	s.mu.Unlock()

	type result struct {
		q *Quote
		d *Decline
	}
	results := make([]result, len(views))
	var wg sync.WaitGroup
	for i := range views {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			q, d := quoteHandler(views[i], in)
			results[i] = result{q, d}
		}(i)
	}
	wg.Wait()

	qr := &QuoteRequest{Input: in, Quotes: []Quote{}, Declines: []Decline{}, Fanout: len(views)}
	for _, r := range results {
		if r.q != nil {
			qr.Quotes = append(qr.Quotes, *r.q)
		} else {
			qr.Declines = append(qr.Declines, *r.d)
		}
	}
	sort.SliceStable(qr.Quotes, func(i, j int) bool {
		if qr.Quotes[i].PriceHr != qr.Quotes[j].PriceHr {
			return qr.Quotes[i].PriceHr < qr.Quotes[j].PriceHr
		}
		return qr.Quotes[i].ProviderID < qr.Quotes[j].ProviderID
	})
	sort.SliceStable(qr.Declines, func(i, j int) bool { return qr.Declines[i].ProviderID < qr.Declines[j].ProviderID })
	if len(qr.Quotes) > 0 {
		qr.Best = qr.Quotes[0].ProviderID
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	qr.ID = s.next("rq")
	s.Requests = append([]*QuoteRequest{qr}, s.Requests...)
	return *qr, nil
}

func quoteHandler(v providerView, in QuoteInput) (*Quote, *Decline) {
	decline := func(format string, a ...any) (*Quote, *Decline) {
		return nil, &Decline{ProviderID: v.p.ID, Provider: v.p.Name, Reason: fmt.Sprintf(format, a...)}
	}
	var gpuOffers, regionOffers, match []Offer
	for _, o := range v.offers {
		if o.GPU != in.GPU {
			continue
		}
		gpuOffers = append(gpuOffers, o)
		if o.Region != in.Region {
			continue
		}
		regionOffers = append(regionOffers, o)
		if in.Interconnect == "" || o.Interconnect == in.Interconnect {
			match = append(match, o)
		}
	}
	switch {
	case len(gpuOffers) == 0:
		return decline("does not offer %s", in.GPU)
	case len(regionOffers) == 0:
		return decline("has no %s capacity in %s (serves %s)", in.GPU, in.Region, strings.Join(v.p.Regions, ", "))
	case len(match) == 0:
		var ics []string
		for _, o := range regionOffers {
			ics = append(ics, o.Interconnect)
		}
		return decline("%s in %s is only available on %s, not %s", in.GPU, in.Region, strings.Join(ics, "/"), in.Interconnect)
	case in.Quantity > v.p.MaxQty:
		return decline("%d GPUs exceeds the largest block it will commit (%d)", in.Quantity, v.p.MaxQty)
	}
	base := match[0].PriceHr
	for _, o := range match {
		if o.PriceHr < base {
			base = o.PriceHr
		}
	}
	term := in.TermMonths
	if term > 36 {
		term = 36
	}
	disc := (0.06 + 0.005*float64(term-12)) * v.p.TermFactor
	if disc > 0.35 {
		disc = 0.35
	}
	price := round2(base * (1 - disc))
	monthly := round2(price * 730 * float64(in.Quantity))
	return &Quote{
		ProviderID: v.p.ID, Provider: v.p.Name, PriceHr: price, OnDemandHr: base,
		SavingsPct: round2(disc * 100), MonthlyTotal: monthly,
		CommitTotal: round2(monthly * float64(in.TermMonths)),
		LeadDays:    v.p.LeadDays + in.Quantity/64, Interconnect: match[0].Interconnect,
	}, nil
}

func (s *Store) ListQuoteRequests() []QuoteRequest {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := []QuoteRequest{}
	for _, r := range s.Requests {
		out = append(out, *r)
	}
	return out
}

func (s *Store) AcceptQuote(requestID, providerID string) (QuoteRequest, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, r := range s.Requests {
		if r.ID != requestID {
			continue
		}
		if r.Accepted != "" {
			return QuoteRequest{}, invalid("request %s already accepted %s", r.ID, r.Accepted)
		}
		for _, q := range r.Quotes {
			if q.ProviderID == providerID {
				r.Accepted = providerID
				return *r, nil
			}
		}
		return QuoteRequest{}, invalid("%s did not quote request %s", providerID, r.ID)
	}
	return QuoteRequest{}, fmt.Errorf("%w: quote request %q", ErrNotFound, requestID)
}
