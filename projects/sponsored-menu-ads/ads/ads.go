// Package ads serves sponsored products on a dispensary menu: eligibility, pacing,
// a second-price auction, exactly-once click billing and purchase attribution.
package ads

import (
	"errors"
	"fmt"
	"sort"
	"sync"
)

const (
	clickWindowHours = 7 * 24
	viewWindowHours  = 24
	floorCents       = 25
)

type Product struct {
	ID       string `json:"id"`
	Name     string `json:"name"`
	Brand    string `json:"brand"`
	Category string `json:"category"`
	Price    int    `json:"price_cents"`
}

// Money is integer cents throughout.
type Campaign struct {
	ID          string  `json:"id"`
	ProductID   string  `json:"product_id"`
	Bid         int     `json:"max_cpc_cents"`
	DailyBudget int     `json:"daily_budget_cents"`
	ClickRate   float64 `json:"predicted_click_rate"`
}

type Stats struct {
	Impressions int `json:"impressions"`
	Clicks      int `json:"clicks"`
	Spend       int `json:"spend_cents"`
	Orders      int `json:"orders"`
	Sales       int `json:"sales_cents"`
}

type Placement struct {
	Token   string  `json:"token"`
	Slot    int     `json:"slot"`
	Product Product `json:"product"`
	Brand   string  `json:"brand"`
	Price   int     `json:"cpc_cents"`
	Bid     int     `json:"max_cpc_cents"`
}

type Skip struct {
	Campaign string `json:"campaign"`
	Brand    string `json:"brand"`
	Reason   string `json:"reason"`
}

type Decision struct {
	ID         string      `json:"decision_id"`
	Hour       int         `json:"hour"`
	Placements []Placement `json:"placements"`
	Skipped    []Skip      `json:"skipped"`
}

type served struct {
	campaign, product, shopper string
	price, hour                int
	seen, clicked              bool
	clickHour                  int
}

type EventResult struct {
	Status   string `json:"status"`
	Billed   int    `json:"billed_cents"`
	Campaign string `json:"campaign,omitempty"`
	Via      string `json:"attributed_via,omitempty"`
}

type Server struct {
	mu        sync.Mutex
	Pacing    bool
	hour      int
	seq       int
	products  map[string]Product
	campaigns []Campaign
	stats     map[string]*Stats
	served    map[string]*served
	byShopper map[string][]string
	orders    map[string]EventResult
}

var (
	ErrUnknownToken = errors.New("unknown token")
	ErrBadEvent     = errors.New("type must be impression or click")
)

func Catalog() []Product {
	return []Product{
		{"p1", "Citrus Gummies 100mg", "Sunfold", "Edibles", 1800},
		{"p2", "Dark Chocolate Squares", "Marrow & Oak", "Edibles", 2200},
		{"p3", "Berry Chews 50mg", "Little Harbor", "Edibles", 1400},
		{"p4", "Night Blend Gummies", "Tidewater", "Edibles", 2000},
		{"p5", "Peach Seltzer 4-pack", "Fizz Garden", "Drinks", 1600},
		{"p6", "Blue Ridge Flower 3.5g", "Northslope", "Flower", 3500},
		{"p7", "Lime Vape Cartridge", "Cloudline", "Vapes", 3000},
		{"p8", "Mint Pre-roll 5-pack", "Northslope", "Pre-rolls", 2800},
	}
}

func Campaigns() []Campaign {
	return []Campaign{
		{"c-sunfold", "p1", 120, 6000, 0.050},
		{"c-marrow", "p2", 150, 4000, 0.035},
		{"c-harbor", "p3", 90, 3000, 0.045},
		{"c-tide", "p4", 70, 2500, 0.040},
		{"c-fizz", "p5", 80, 2000, 0.030},
		{"c-cloud", "p7", 110, 3500, 0.025},
	}
}

func New() *Server {
	s := &Server{Pacing: true, hour: 14, products: map[string]Product{}, campaigns: Campaigns(),
		stats: map[string]*Stats{}, served: map[string]*served{}, byShopper: map[string][]string{}, orders: map[string]EventResult{}}
	for _, p := range Catalog() {
		s.products[p.ID] = p
	}
	for _, c := range s.campaigns {
		s.stats[c.ID] = &Stats{}
	}
	return s
}

// allowance is the spend a campaign may have reached by the end of the given hour.
func allowance(budget, hour int, pacing bool) int {
	if !pacing {
		return budget
	}
	return budget * (hour + 1) / 24
}

// Decide picks up to slots sponsored products for a category ("" means any).
func (s *Server) Decide(shopper, category string, slots int) Decision {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.decide(shopper, category, slots)
}

func (s *Server) decide(shopper, category string, slots int) Decision {
	type cand struct {
		c     Campaign
		p     Product
		score float64
	}
	s.seq++
	d := Decision{ID: fmt.Sprintf("d%d", s.seq), Hour: s.hour, Placements: []Placement{}, Skipped: []Skip{}}
	cands := make([]cand, 0, len(s.campaigns))
	for _, c := range s.campaigns {
		p := s.products[c.ProductID]
		if category != "" && p.Category != category {
			continue
		}
		spent := s.stats[c.ID].Spend
		switch {
		case c.DailyBudget-spent < c.Bid:
			d.Skipped = append(d.Skipped, Skip{c.ID, p.Brand, "daily budget used up"})
		case spent >= allowance(c.DailyBudget, s.hour, s.Pacing):
			d.Skipped = append(d.Skipped, Skip{c.ID, p.Brand, "held back by pacing until a later hour"})
		default:
			cands = append(cands, cand{c, p, float64(c.Bid) * c.ClickRate})
		}
	}
	sort.SliceStable(cands, func(i, j int) bool { return cands[i].score > cands[j].score })
	for i := 0; i < len(cands) && i < slots; i++ {
		w := cands[i]
		price := floorCents
		if i+1 < len(cands) {
			price = int(cands[i+1].score/w.c.ClickRate) + 1
		}
		price = min(max(price, floorCents), w.c.Bid)
		token := fmt.Sprintf("%s-%d", d.ID, i+1)
		s.served[token] = &served{campaign: w.c.ID, product: w.p.ID, shopper: shopper, price: price, hour: s.hour}
		s.byShopper[shopper] = append(s.byShopper[shopper], token)
		d.Placements = append(d.Placements, Placement{token, i + 1, w.p, w.p.Brand, price, w.c.Bid})
	}
	return d
}

// Event records an impression or click. Each token is counted and billed once.
func (s *Server) Event(token, kind string) (EventResult, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.event(token, kind)
}

func (s *Server) event(token, kind string) (EventResult, error) {
	if kind != "impression" && kind != "click" {
		return EventResult{}, ErrBadEvent
	}
	v, ok := s.served[token]
	if !ok {
		return EventResult{}, ErrUnknownToken
	}
	st := s.stats[v.campaign]
	res := EventResult{Status: "recorded", Campaign: v.campaign}
	if kind == "impression" {
		if v.seen {
			res.Status = "duplicate"
			return res, nil
		}
		v.seen = true
		st.Impressions++
		return res, nil
	}
	if v.clicked {
		res.Status = "duplicate"
		return res, nil
	}
	v.clicked, v.clickHour = true, s.hour
	st.Clicks++
	budget := 0
	for _, c := range s.campaigns {
		if c.ID == v.campaign {
			budget = c.DailyBudget
		}
	}
	// Several ads can be in flight when a budget runs low; the overflow is free, never overspent.
	res.Billed = min(v.price, budget-st.Spend)
	st.Spend += res.Billed
	return res, nil
}

// Purchase credits an order line to the last click within 7 days, else the last
// viewed impression within 24 hours. An order id is only counted once per product.
func (s *Server) Purchase(orderID, shopper, productID string) (EventResult, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	p, ok := s.products[productID]
	if !ok {
		return EventResult{}, errors.New("unknown product")
	}
	key := orderID + "/" + productID
	if prior, ok := s.orders[key]; ok {
		prior.Status = "duplicate"
		return prior, nil
	}
	res := EventResult{Status: "unattributed"}
	var click, view *served
	for _, t := range s.byShopper[shopper] {
		v := s.served[t]
		if v.product != productID {
			continue
		}
		if v.clicked && s.hour-v.clickHour <= clickWindowHours {
			click = v
		}
		if v.seen && s.hour-v.hour <= viewWindowHours {
			view = v
		}
	}
	hit, via := click, "click"
	if hit == nil {
		hit, via = view, "view"
	}
	if hit != nil {
		res = EventResult{Status: "attributed", Campaign: hit.campaign, Via: via}
		s.stats[hit.campaign].Orders++
		s.stats[hit.campaign].Sales += p.Price
	}
	s.orders[key] = res
	return res, nil
}

type CampaignReport struct {
	Campaign
	Stats
	Product Product `json:"product"`
}

func (s *Server) Report() []CampaignReport {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := make([]CampaignReport, 0, len(s.campaigns))
	for _, c := range s.campaigns {
		out = append(out, CampaignReport{c, *s.stats[c.ID], s.products[c.ProductID]})
	}
	return out
}

func (s *Server) Hour() int {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.hour
}
