package posdesk

import (
	"fmt"
	"strings"
	"time"
)

type Sale struct {
	ID       string    `json:"id"`
	Provider string    `json:"provider"`
	Group    string    `json:"group"`
	Venue    string    `json:"venue"`
	Kind     string    `json:"kind"`
	SKU      string    `json:"sku"`
	Item     string    `json:"item"`
	Qty      int       `json:"qty"`
	Cents    int       `json:"cents"`
	At       time.Time `json:"at"`
}

type Page struct {
	Provider string
	Group    string
	Venue    string
	Seq      int
	Body     []byte
	Flaky    bool
}

type Issue struct {
	Rule     string `json:"rule"`
	Provider string `json:"provider"`
	Group    string `json:"group"`
	Venue    string `json:"venue"`
	Row      string `json:"row"`
	Detail   string `json:"detail"`
}

type Event struct {
	At   string `json:"at"`
	Kind string `json:"kind"`
	Msg  string `json:"msg"`
}

type Catalog struct {
	Name  string
	Price int
}

var Skus = map[string]Catalog{
	"VOD-01": {"Well Vodka", 700}, "WHK-02": {"Rye Whiskey", 900}, "GIN-03": {"London Dry Gin", 850},
	"TEQ-04": {"Blanco Tequila", 800}, "RUM-05": {"Dark Rum", 750}, "BER-06": {"Lager Draft", 600},
	"BER-07": {"IPA Draft", 700}, "WIN-08": {"House Red", 1000}, "WIN-09": {"House White", 1000},
	"MIX-10": {"Tonic", 300}, "LIQ-11": {"Amaro", 1100}, "BRB-12": {"Bourbon", 950},
}

var SkuOrder = []string{"VOD-01", "WHK-02", "GIN-03", "TEQ-04", "RUM-05", "BER-06", "BER-07", "WIN-08", "WIN-09", "MIX-10", "LIQ-11", "BRB-12"}

func Dollars(c int) string {
	sign := ""
	if c < 0 {
		sign, c = "-", -c
	}
	return fmt.Sprintf("%s$%d.%02d", sign, c/100, c%100)
}

func slug(s string) string {
	return strings.ToLower(strings.ReplaceAll(s, " ", ""))
}
