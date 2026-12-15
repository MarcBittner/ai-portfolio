package channel

import (
	"strings"
	"testing"
	"time"
)

func good() Product {
	return Product{
		SKU: "LMP-101", Title: "Brass Desk Lamp", Category: "Lighting", Brand: "Brightwell Home",
		UPC: "036000291452", Color: "brass", Material: "metal", Condition: "new",
		WeightG: 1200, PriceCents: 4900, Qty: 10,
	}
}

func clockAt(t *time.Time) func() time.Time { return func() time.Time { return *t } }

func TestUPCCheckDigit(t *testing.T) {
	if !ValidUPC("036000291452") {
		t.Fatal("known good UPC rejected")
	}
	if ValidUPC("036000291453") {
		t.Fatal("bad check digit accepted")
	}
	if ValidUPC("0360002914") || ValidUPC("03600029145x") {
		t.Fatal("malformed UPC accepted")
	}
}

func TestEachChannelMapsFields(t *testing.T) {
	now := time.Unix(0, 0)
	reg := NewRegistry(1, clockAt(&now))
	want := map[string][]string{
		"meridian":   {"item_name", "brand_name", "external_product_id", "list_price", "stock_level"},
		"birchline":  {"name", "cat", "condition", "price_cents", "inventory"},
		"tallowpost": {"headline", "gtin", "ship_weight_kg", "amount", "on_hand"},
		"quillhaus":  {"title", "attributes", "unit_price", "available"},
	}
	for id, keys := range want {
		c, ok := reg.Get(id)
		if !ok {
			t.Fatalf("channel %s missing", id)
		}
		if issues := c.Validate(good()); len(issues) != 0 {
			t.Fatalf("%s rejected a good product: %v", id, issues)
		}
		got := c.Map(good())
		for _, k := range keys {
			if _, ok := got[k]; !ok {
				t.Errorf("%s payload lacks %s: %v", id, k, got)
			}
		}
	}
	m, _ := reg.Get("meridian")
	if m.Map(good())["list_price"] != "49.00" {
		t.Errorf("price not mapped to a decimal string")
	}
	tp, _ := reg.Get("tallowpost")
	if tp.Map(good())["gtin"] != "00036000291452" || tp.Map(good())["ship_weight_kg"] != "1.200" {
		t.Errorf("tallowpost mapping wrong: %v", tp.Map(good()))
	}
}

func TestEachChannelRejectsMissingRequiredField(t *testing.T) {
	now := time.Unix(0, 0)
	reg := NewRegistry(1, clockAt(&now))
	blank := map[string]func(*Product){
		"title":       func(p *Product) { p.Title = "" },
		"brand":       func(p *Product) { p.Brand = "" },
		"upc":         func(p *Product) { p.UPC = "" },
		"weight_g":    func(p *Product) { p.WeightG = 0 },
		"color":       func(p *Product) { p.Color = "" },
		"material":    func(p *Product) { p.Material = "" },
		"condition":   func(p *Product) { p.Condition = "" },
		"category":    func(p *Product) { p.Category = "" },
		"price_cents": func(p *Product) { p.PriceCents = 0 },
	}
	for _, c := range reg.All() {
		for _, field := range c.Required {
			p := good()
			blank[field](&p)
			found := false
			for _, is := range c.Validate(p) {
				if is.Field == field {
					found = true
				}
			}
			if !found {
				t.Errorf("%s accepted a product with %s blanked", c.ID, field)
			}
		}
	}
}

func TestTitleLimitsDiffer(t *testing.T) {
	now := time.Unix(0, 0)
	reg := NewRegistry(1, clockAt(&now))
	p := good()
	p.Title = strings.Repeat("a", 70)
	pass := map[string]bool{"meridian": true, "birchline": true, "tallowpost": false, "quillhaus": true}
	for id, ok := range pass {
		c, _ := reg.Get(id)
		if got := len(c.Validate(p)) == 0; got != ok {
			t.Errorf("%s: 70-character title accepted=%v, want %v", id, got, ok)
		}
	}
}

func TestQuillhausColourList(t *testing.T) {
	now := time.Unix(0, 0)
	c, _ := NewRegistry(1, clockAt(&now)).Get("quillhaus")
	p := good()
	p.Color = "chartreuse"
	if issues := c.Validate(p); len(issues) != 1 || issues[0].Code != "not_allowed" {
		t.Fatalf("unexpected issues %v", issues)
	}
}

func TestEachChannelHonoursItsRateLimit(t *testing.T) {
	now := time.Unix(1000, 0)
	reg := NewRegistry(1, clockAt(&now))
	for _, c := range reg.All() {
		for i := 0; i < c.Burst; i++ {
			if ok, _ := c.Allow(); !ok {
				t.Fatalf("%s refused call %d inside its burst of %d", c.ID, i+1, c.Burst)
			}
		}
		ok, wait := c.Allow()
		if ok {
			t.Fatalf("%s allowed a call beyond its burst", c.ID)
		}
		if wait <= 0 || wait > time.Second {
			t.Fatalf("%s reported an odd wait %v", c.ID, wait)
		}
		now = now.Add(time.Duration(float64(time.Second)/c.RatePerSec) + time.Millisecond)
		if ok, _ := c.Allow(); !ok {
			t.Fatalf("%s did not refill after one interval", c.ID)
		}
		now = now.Add(time.Hour)
	}
}

func TestRateScaleSpeedsTheLimiter(t *testing.T) {
	now := time.Unix(0, 0)
	slow := NewRegistry(1, clockAt(&now))
	fast := NewRegistry(100, clockAt(&now))
	s, _ := slow.Get("quillhaus")
	f, _ := fast.Get("quillhaus")
	for i := 0; i < 2; i++ {
		s.Allow()
		f.Allow()
	}
	_, ws := s.Allow()
	_, wf := f.Allow()
	if wf >= ws {
		t.Fatalf("scaled limiter waits %v, unscaled %v", wf, ws)
	}
}
