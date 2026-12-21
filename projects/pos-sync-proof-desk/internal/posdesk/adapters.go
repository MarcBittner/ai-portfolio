package posdesk

import (
	"encoding/csv"
	"encoding/json"
	"fmt"
	"math"
	"strconv"
	"strings"
	"time"
)

type Adapter struct {
	Name  string
	Kind  string
	Parse func(body []byte, lenient bool) ([]Sale, int, error)
}

func parseMoney(s string, lenient bool) (int, error) {
	if lenient {
		s = strings.NewReplacer("$", "", ",", "").Replace(strings.TrimSpace(s))
	}
	f, err := strconv.ParseFloat(s, 64)
	if err != nil {
		return 0, fmt.Errorf("money %q: %w", s, err)
	}
	return int(math.Round(f * 100)), nil
}

func ringside() Adapter {
	return Adapter{Name: "ringside", Kind: "sale", Parse: func(body []byte, _ bool) ([]Sale, int, error) {
		var p struct {
			Lines []struct {
				ID    string `json:"id"`
				SKU   string `json:"sku"`
				Name  string `json:"name"`
				Qty   int    `json:"qty"`
				Cents int    `json:"cents"`
				TS    string `json:"ts"`
			} `json:"lines"`
			Total int `json:"total_cents"`
		}
		if err := json.Unmarshal(body, &p); err != nil {
			return nil, 0, err
		}
		out := make([]Sale, 0, len(p.Lines))
		for _, l := range p.Lines {
			at, err := time.Parse(time.RFC3339, l.TS)
			if err != nil {
				return nil, 0, fmt.Errorf("line %s: %w", l.ID, err)
			}
			out = append(out, Sale{ID: l.ID, Kind: "sale", SKU: l.SKU, Item: l.Name, Qty: l.Qty, Cents: l.Cents, At: at})
		}
		return out, p.Total, nil
	}}
}

func tabline() Adapter {
	return Adapter{Name: "tabline", Kind: "sale", Parse: func(body []byte, lenient bool) ([]Sale, int, error) {
		var p struct {
			Checks []struct {
				Check  string `json:"check"`
				Closed string `json:"closed"`
				Items  []struct {
					UPC   string `json:"upc"`
					Desc  string `json:"desc"`
					N     int    `json:"n"`
					Price string `json:"price"`
				} `json:"items"`
			} `json:"checks"`
			Total string `json:"total"`
		}
		if err := json.Unmarshal(body, &p); err != nil {
			return nil, 0, err
		}
		var out []Sale
		for _, c := range p.Checks {
			at, err := time.Parse("2006-01-02 15:04", c.Closed)
			if err != nil {
				return nil, 0, fmt.Errorf("check %s: %w", c.Check, err)
			}
			for i, it := range c.Items {
				price, err := parseMoney(it.Price, lenient)
				if err != nil {
					return nil, 0, fmt.Errorf("check %s: %w", c.Check, err)
				}
				out = append(out, Sale{ID: fmt.Sprintf("%s-%d", c.Check, i+1), Kind: "sale", SKU: it.UPC, Item: it.Desc, Qty: it.N, Cents: it.N * price, At: at})
			}
		}
		total, err := parseMoney(p.Total, lenient)
		if err != nil {
			return nil, 0, err
		}
		return out, total, nil
	}}
}

func invoices() Adapter {
	return Adapter{Name: "invoices", Kind: "purchase", Parse: func(body []byte, lenient bool) ([]Sale, int, error) {
		rows, err := csv.NewReader(strings.NewReader(string(body))).ReadAll()
		if err != nil {
			return nil, 0, err
		}
		var out []Sale
		total := 0
		for i, r := range rows {
			if i == 0 {
				continue
			}
			if len(r) < 6 {
				return nil, 0, fmt.Errorf("row %d: %d columns", i, len(r))
			}
			if r[0] == "TOTAL" {
				total, err = parseMoney(r[5], lenient)
				if err != nil {
					return nil, 0, err
				}
				continue
			}
			qty, err := strconv.Atoi(r[3])
			if err != nil {
				return nil, 0, fmt.Errorf("row %d qty: %w", i, err)
			}
			cost, err := parseMoney(r[4], lenient)
			if err != nil {
				return nil, 0, err
			}
			at, err := time.Parse("2006-01-02", r[5])
			if err != nil {
				return nil, 0, fmt.Errorf("row %d date: %w", i, err)
			}
			out = append(out, Sale{ID: fmt.Sprintf("%s-%d", r[0], i), Kind: "purchase", SKU: r[1], Item: r[2], Qty: qty, Cents: qty * cost, At: at})
		}
		return out, total, nil
	}}
}
