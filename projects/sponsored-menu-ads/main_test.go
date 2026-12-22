package main

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"

	"sponsoredmenu/client"
)

func TestSDKAgainstAPI(t *testing.T) {
	ts := httptest.NewServer(handler())
	defer ts.Close()
	c, ctx := client.New(ts.URL), context.Background()
	d, err := c.Decide(ctx, "shopper-1", "Edibles", 2)
	if err != nil || len(d.Placements) != 2 {
		t.Fatalf("decide: %v %+v", err, d)
	}
	p := d.Placements[0]
	if r, err := c.Event(ctx, p.Token, "click"); err != nil || r.Billed != p.Price {
		t.Fatalf("click: %v %+v", err, r)
	}
	if r, err := c.Purchase(ctx, "o1", "shopper-1", p.Product.ID); err != nil || r.Via != "click" {
		t.Fatalf("purchase: %v %+v", err, r)
	}
	if _, err := c.Decide(ctx, "", "", 2); err == nil {
		t.Fatal("empty shopper accepted")
	}
	for _, path := range []string{"/", "/sdk.js", "/health"} {
		res, err := http.Get(ts.URL + path)
		if err != nil || res.StatusCode != 200 {
			t.Fatalf("%s: %v", path, err)
		}
		res.Body.Close()
	}
}
