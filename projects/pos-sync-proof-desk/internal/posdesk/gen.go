package posdesk

import (
	"encoding/json"
	"fmt"
	"hash/fnv"
	"math/rand"
	"strings"
	"time"
)

type Venue struct {
	Name     string
	Provider string
	Quirk    string
}

type Group struct {
	Name   string
	Note   string
	Venues []Venue
}

var Groups = []Group{
	{Name: "Harbor Taverns", Note: "two bars, clean exports", Venues: []Venue{
		{"Pier 9", "ringside", ""}, {"Dock Lane", "ringside", ""}, {"Pier 9 Cellar", "invoices", ""}}},
	{Name: "Brass Rail Group", Note: "three bars, messy real-world exports", Venues: []Venue{
		{"Rail North", "tabline", "dollar-format"}, {"Rail South", "tabline", "voids"},
		{"Rail Bar", "ringside", "stale-total"}, {"Rail Annex", "ringside", "unmapped"}}},
	{Name: "Lantern Hospitality", Note: "four venues on three systems", Venues: []Venue{
		{"Lantern Roof", "ringside", "flaky"}, {"Lantern Hall", "tabline", "future-ts"},
		{"Lantern Pantry", "invoices", "unmapped"}}},
}

const pagesPerVenue = 3
const rowsPerPage = 12

var base = time.Date(2026, 12, 1, 17, 0, 0, 0, time.UTC)

func GenPages(g Group) []Page {
	var out []Page
	for _, v := range g.Venues {
		h := fnv.New64a()
		h.Write([]byte(g.Name + v.Name))
		rng := rand.New(rand.NewSource(int64(h.Sum64() >> 1)))
		for seq := 1; seq <= pagesPerVenue; seq++ {
			p := Page{Provider: v.Provider, Group: g.Name, Venue: v.Name, Seq: seq}
			switch v.Provider {
			case "ringside":
				p.Body = ringsidePage(rng, v, slug(v.Name), seq)
			case "tabline":
				p.Body = tablinePage(rng, v, slug(v.Name), seq)
			default:
				p.Body = invoicePage(rng, v, slug(v.Name), seq)
			}
			p.Flaky = v.Quirk == "flaky" && seq == 2
			out = append(out, p)
		}
	}
	return out
}

func pick(rng *rand.Rand, v Venue, seq, i int) (sku string, qty int) {
	sku = SkuOrder[rng.Intn(len(SkuOrder))]
	qty = 1 + rng.Intn(3)
	if v.Quirk == "unmapped" && i%6 == 0 {
		sku = fmt.Sprintf("ZZ-%02d", 90+i)
	}
	return
}

func ts(seq, i int) time.Time {
	return base.Add(time.Duration(seq*120+i*7) * time.Minute)
}

func ringsidePage(rng *rand.Rand, v Venue, code string, seq int) []byte {
	type line struct {
		ID    string `json:"id"`
		SKU   string `json:"sku"`
		Name  string `json:"name"`
		Qty   int    `json:"qty"`
		Cents int    `json:"cents"`
		TS    string `json:"ts"`
	}
	var lines []line
	sum := 0
	for i := 0; i < rowsPerPage; i++ {
		sku, qty := pick(rng, v, seq, i)
		c, ok := Skus[sku]
		if !ok {
			c = Catalog{"Unknown item", 800}
		}
		at := ts(seq, i)
		if v.Quirk == "future-ts" && seq == 1 && i == 3 {
			at = time.Date(2031, 3, 1, 20, 0, 0, 0, time.UTC)
		}
		l := line{ID: fmt.Sprintf("rs-%s-%d-%02d", code, seq, i), SKU: sku, Name: c.Name, Qty: qty, Cents: qty * c.Price, TS: at.Format(time.RFC3339)}
		sum += l.Cents
		lines = append(lines, l)
	}
	total := sum
	if v.Quirk == "stale-total" && seq == 3 {
		total = sum + 1450
	}
	b, _ := json.Marshal(map[string]any{"lines": lines, "total_cents": total})
	return b
}

func tablinePage(rng *rand.Rand, v Venue, code string, seq int) []byte {
	type item struct {
		UPC   string `json:"upc"`
		Desc  string `json:"desc"`
		N     int    `json:"n"`
		Price string `json:"price"`
	}
	type check struct {
		Check  string `json:"check"`
		Closed string `json:"closed"`
		Items  []item `json:"items"`
	}
	fancy := v.Quirk == "dollar-format" && seq == 2
	money := func(c int) string {
		if fancy {
			return Dollars(c)
		}
		return fmt.Sprintf("%d.%02d", c/100, c%100)
	}
	var checks []check
	sum := 0
	for i := 0; i < rowsPerPage/3; i++ {
		ch := check{Check: fmt.Sprintf("tl-%s-%d-%02d", code, seq, i), Closed: ts(seq, i*3).Format("2006-01-02 15:04")}
		if v.Quirk == "future-ts" && seq == 1 && i == 1 {
			ch.Closed = "2031-03-01 20:00"
		}
		for j := 0; j < 3; j++ {
			sku, qty := pick(rng, v, seq, i*3+j)
			c, ok := Skus[sku]
			if !ok {
				c = Catalog{"Unknown item", 800}
			}
			if v.Quirk == "voids" && j == 2 && i%2 == 0 {
				qty = -1
			}
			ch.Items = append(ch.Items, item{sku, c.Name, qty, money(c.Price)})
			sum += qty * c.Price
		}
		checks = append(checks, ch)
	}
	b, _ := json.Marshal(map[string]any{"checks": checks, "total": money(sum)})
	return b
}

func invoicePage(rng *rand.Rand, v Venue, code string, seq int) []byte {
	var sb strings.Builder
	sb.WriteString("invoice,sku,desc,qty,unit_cost,date\n")
	sum := 0
	inv := fmt.Sprintf("inv-%s-%d", code, seq)
	for i := 0; i < rowsPerPage/2; i++ {
		sku, qty := pick(rng, v, seq, i)
		c, ok := Skus[sku]
		if !ok {
			c = Catalog{"Unknown item", 800}
		}
		cost := c.Price * 6 / 10
		qty *= 6
		sum += qty * cost
		fmt.Fprintf(&sb, "%s,%s,%s,%d,%d.%02d,%s\n", inv, sku, c.Name, qty, cost/100, cost%100, ts(seq, i).Format("2006-01-02"))
	}
	fmt.Fprintf(&sb, "TOTAL,,,,,%d.%02d\n", sum/100, sum%100)
	return []byte(sb.String())
}
