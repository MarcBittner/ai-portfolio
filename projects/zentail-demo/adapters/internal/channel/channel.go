package channel

import (
	"fmt"
	"strings"
	"time"
	"unicode/utf8"
)

type Product struct {
	SKU        string `json:"sku"`
	Title      string `json:"title"`
	Category   string `json:"category"`
	Brand      string `json:"brand"`
	UPC        string `json:"upc"`
	Color      string `json:"color"`
	Material   string `json:"material"`
	Condition  string `json:"condition"`
	WeightG    int    `json:"weight_g"`
	PriceCents int    `json:"price_cents"`
	Qty        int    `json:"qty"`
}

type Issue struct {
	Field   string `json:"field"`
	Code    string `json:"code"`
	Message string `json:"message"`
}

type Info struct {
	ID         string            `json:"id"`
	Name       string            `json:"name"`
	Required   []string          `json:"required"`
	TitleMax   int               `json:"title_max"`
	RatePerSec float64           `json:"rate_per_sec"`
	Burst      int               `json:"burst"`
	Mapping    map[string]string `json:"mapping"`
	Rules      []string          `json:"rules"`
}

type Channel struct {
	Info
	validate func(Product) []Issue
	mapOut   func(Product) map[string]any
	limiter  *Limiter
}

func (c *Channel) Validate(p Product) []Issue { return c.validate(p) }

func (c *Channel) Map(p Product) map[string]any { return c.mapOut(p) }

func (c *Channel) Allow() (bool, time.Duration) { return c.limiter.Allow() }

func (c *Channel) ExternalID(p Product) string { return c.ID + "-" + strings.ToLower(p.SKU) }

type Registry struct {
	order []string
	byID  map[string]*Channel
}

func NewRegistry(scale float64, now func() time.Time) *Registry {
	if scale <= 0 {
		scale = 1
	}
	r := &Registry{byID: map[string]*Channel{}}
	for _, c := range []*Channel{meridian(), birchline(), tallowpost(), quillhaus()} {
		c.limiter = NewLimiter(c.RatePerSec*scale, c.Burst, now)
		r.order = append(r.order, c.ID)
		r.byID[c.ID] = c
	}
	return r
}

func (r *Registry) Get(id string) (*Channel, bool) {
	c, ok := r.byID[id]
	return c, ok
}

func (r *Registry) All() []*Channel {
	out := make([]*Channel, 0, len(r.order))
	for _, id := range r.order {
		out = append(out, r.byID[id])
	}
	return out
}

func money(cents int) string { return fmt.Sprintf("%d.%02d", cents/100, cents%100) }

func missing(field string) Issue {
	return Issue{Field: field, Code: "missing_required", Message: "required field " + field + " is empty"}
}

func requireText(is []Issue, field, v string) []Issue {
	if strings.TrimSpace(v) == "" {
		return append(is, missing(field))
	}
	return is
}

func titleRules(is []Issue, title string, max int) []Issue {
	if strings.TrimSpace(title) == "" {
		return append(is, missing("title"))
	}
	if n := utf8.RuneCountInString(title); n > max {
		return append(is, Issue{
			Field:   "title",
			Code:    "too_long",
			Message: fmt.Sprintf("title is %d characters, the limit is %d", n, max),
		})
	}
	return is
}

func priceQty(is []Issue, p Product) []Issue {
	if p.PriceCents <= 0 {
		is = append(is, Issue{Field: "price_cents", Code: "out_of_range", Message: "price must be above zero"})
	}
	if p.Qty < 0 {
		is = append(is, Issue{Field: "qty", Code: "out_of_range", Message: "quantity cannot be negative"})
	}
	return is
}

func ValidUPC(upc string) bool {
	if len(upc) != 12 {
		return false
	}
	sum := 0
	for i := 0; i < 11; i++ {
		d := int(upc[i] - '0')
		if d < 0 || d > 9 {
			return false
		}
		if i%2 == 0 {
			sum += d * 3
		} else {
			sum += d
		}
	}
	last := int(upc[11] - '0')
	return last >= 0 && last <= 9 && (10-sum%10)%10 == last
}

func upcRules(is []Issue, upc string) []Issue {
	if strings.TrimSpace(upc) == "" {
		return append(is, missing("upc"))
	}
	if !ValidUPC(upc) {
		return append(is, Issue{Field: "upc", Code: "bad_check_digit", Message: "upc " + upc + " fails the UPC-A check digit"})
	}
	return is
}

func meridian() *Channel {
	return &Channel{
		Info: Info{
			ID:         "meridian",
			Name:       "Meridian Market",
			Required:   []string{"title", "brand", "upc", "price_cents"},
			TitleMax:   80,
			RatePerSec: 8,
			Burst:      4,
			Mapping: map[string]string{
				"title": "item_name", "brand": "brand_name", "upc": "external_product_id",
				"price_cents": "list_price", "qty": "stock_level",
			},
			Rules: []string{"title up to 80 characters", "brand required", "upc must pass the UPC-A check digit", "price as a decimal string"},
		},
		validate: func(p Product) []Issue {
			var is []Issue
			is = titleRules(is, p.Title, 80)
			is = requireText(is, "brand", p.Brand)
			is = upcRules(is, p.UPC)
			return priceQty(is, p)
		},
		mapOut: func(p Product) map[string]any {
			return map[string]any{
				"item_name": p.Title, "brand_name": p.Brand, "external_product_id": p.UPC,
				"list_price": money(p.PriceCents), "stock_level": p.Qty,
			}
		},
	}
}

var birchlineCategories = map[string]string{"Lighting": "HL-12", "Kitchen": "KT-07"}

func birchline() *Channel {
	return &Channel{
		Info: Info{
			ID:         "birchline",
			Name:       "Birchline",
			Required:   []string{"title", "category", "condition", "price_cents"},
			TitleMax:   120,
			RatePerSec: 5,
			Burst:      3,
			Mapping: map[string]string{
				"title": "name", "category": "cat", "condition": "condition",
				"price_cents": "price_cents", "qty": "inventory",
			},
			Rules: []string{"title up to 120 characters", "category mapped to a Birchline category code", "condition is new, refurbished or used", "price in integer cents"},
		},
		validate: func(p Product) []Issue {
			var is []Issue
			is = titleRules(is, p.Title, 120)
			if _, ok := birchlineCategories[p.Category]; !ok {
				is = append(is, Issue{Field: "category", Code: "not_allowed", Message: "category " + p.Category + " has no Birchline category code"})
			}
			switch p.Condition {
			case "new", "refurbished", "used":
			case "":
				is = append(is, missing("condition"))
			default:
				is = append(is, Issue{Field: "condition", Code: "not_allowed", Message: "condition must be new, refurbished or used"})
			}
			return priceQty(is, p)
		},
		mapOut: func(p Product) map[string]any {
			return map[string]any{
				"name": p.Title, "cat": birchlineCategories[p.Category], "condition": p.Condition,
				"price_cents": p.PriceCents, "inventory": p.Qty,
			}
		},
	}
}

func tallowpost() *Channel {
	return &Channel{
		Info: Info{
			ID:         "tallowpost",
			Name:       "Tallowpost",
			Required:   []string{"title", "upc", "weight_g", "price_cents"},
			TitleMax:   60,
			RatePerSec: 3,
			Burst:      2,
			Mapping: map[string]string{
				"title": "headline", "upc": "gtin", "weight_g": "ship_weight_kg",
				"price_cents": "amount", "qty": "on_hand",
			},
			Rules: []string{"title up to 60 characters", "upc becomes a 14-digit gtin", "shipping weight between 1 g and 70,000 g", "price at least 1.00"},
		},
		validate: func(p Product) []Issue {
			var is []Issue
			is = titleRules(is, p.Title, 60)
			is = upcRules(is, p.UPC)
			switch {
			case p.WeightG == 0:
				is = append(is, missing("weight_g"))
			case p.WeightG < 1 || p.WeightG > 70000:
				is = append(is, Issue{Field: "weight_g", Code: "out_of_range", Message: "shipping weight must be between 1 g and 70,000 g"})
			}
			if p.PriceCents < 100 {
				is = append(is, Issue{Field: "price_cents", Code: "out_of_range", Message: "price must be at least 1.00"})
			}
			if p.Qty < 0 {
				is = append(is, Issue{Field: "qty", Code: "out_of_range", Message: "quantity cannot be negative"})
			}
			return is
		},
		mapOut: func(p Product) map[string]any {
			return map[string]any{
				"headline": p.Title, "gtin": "00" + p.UPC, "ship_weight_kg": fmt.Sprintf("%.3f", float64(p.WeightG)/1000),
				"amount": money(p.PriceCents), "on_hand": p.Qty,
			}
		},
	}
}

var quillhausColors = []string{"black", "white", "grey", "natural", "brass", "walnut", "blue", "green", "red", "oak"}

func quillhaus() *Channel {
	return &Channel{
		Info: Info{
			ID:         "quillhaus",
			Name:       "Quillhaus",
			Required:   []string{"title", "color", "material", "price_cents"},
			TitleMax:   100,
			RatePerSec: 2,
			Burst:      2,
			Mapping: map[string]string{
				"title": "title", "color": "attributes.colour", "material": "attributes.material",
				"price_cents": "unit_price.amount", "qty": "available",
			},
			Rules: []string{"title up to 100 characters", "colour from the Quillhaus list: " + strings.Join(quillhausColors, ", "), "material required", "price as a decimal with currency"},
		},
		validate: func(p Product) []Issue {
			var is []Issue
			is = titleRules(is, p.Title, 100)
			switch {
			case strings.TrimSpace(p.Color) == "":
				is = append(is, missing("color"))
			case !contains(quillhausColors, strings.ToLower(p.Color)):
				is = append(is, Issue{Field: "color", Code: "not_allowed", Message: "colour " + p.Color + " is not in the Quillhaus list"})
			}
			is = requireText(is, "material", p.Material)
			return priceQty(is, p)
		},
		mapOut: func(p Product) map[string]any {
			return map[string]any{
				"title":      p.Title,
				"attributes": map[string]any{"colour": strings.ToLower(p.Color), "material": p.Material},
				"unit_price": map[string]any{"amount": money(p.PriceCents), "currency": "USD"},
				"available":  p.Qty,
			}
		},
	}
}

func Colors() []string { return append([]string(nil), quillhausColors...) }

func contains(list []string, v string) bool {
	for _, s := range list {
		if s == v {
			return true
		}
	}
	return false
}
