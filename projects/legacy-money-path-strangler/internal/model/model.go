// Package model holds the booking request shape both services accept and exact decimal parsing.
package model

import (
	"fmt"
	"strings"
)

type Line struct {
	Name   string `json:"name"`
	Price  string `json:"price"`
	Qty    int    `json:"qty"`
	TaxBps int    `json:"tax_bps"`
}

type Order struct {
	Ref      string `json:"ref"`
	Key      string `json:"key"`
	Currency string `json:"currency"`
	Lines    []Line `json:"lines"`
}

var Exponent = map[string]int{"USD": 2, "EUR": 2, "GBP": 2, "JPY": 0}

// ParseMinor converts a decimal string to minor units without floats; it rejects more digits than the currency has.
func ParseMinor(s string, exp int) (int64, error) {
	s = strings.TrimSpace(s)
	whole, frac, _ := strings.Cut(s, ".")
	if whole == "" || len(frac) > exp {
		return 0, fmt.Errorf("%q has more than %d decimal places", s, exp)
	}
	var n int64
	for _, c := range whole + frac + strings.Repeat("0", exp-len(frac)) {
		if c < '0' || c > '9' {
			return 0, fmt.Errorf("%q is not a decimal amount", s)
		}
		n = n*10 + int64(c-'0')
	}
	return n, nil
}

func FormatMinor(n int64, exp int) string {
	if exp == 0 {
		return fmt.Sprintf("%d", n)
	}
	p := int64(1)
	for i := 0; i < exp; i++ {
		p *= 10
	}
	return fmt.Sprintf("%d.%0*d", n/p, exp, n%p)
}
