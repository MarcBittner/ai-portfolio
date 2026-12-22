package ads

import (
	"fmt"
	"sync"
	"testing"
)

func TestSecondPriceNeverAboveBid(t *testing.T) {
	d := New().Decide("a", "Edibles", 2)
	if len(d.Placements) != 2 {
		t.Fatalf("placements: %+v", d)
	}
	for _, p := range d.Placements {
		if p.Price > p.Bid || p.Price < 1 || p.Product.Category != "Edibles" {
			t.Fatalf("bad placement %+v", p)
		}
	}
}

func TestClickBilledOnce(t *testing.T) {
	s := New()
	p := s.Decide("a", "Edibles", 1).Placements[0]
	first, _ := s.Event(p.Token, "click")
	again, _ := s.Event(p.Token, "click")
	if first.Billed != p.Price || again.Billed != 0 || again.Status != "duplicate" {
		t.Fatalf("%+v %+v", first, again)
	}
	if _, err := s.Event("nope", "click"); err != ErrUnknownToken {
		t.Fatal("unknown token accepted")
	}
}

func TestBudgetNeverOverspentUnderConcurrency(t *testing.T) {
	s := New()
	s.Pacing = false
	var tokens []string
	for i := 0; i < 500; i++ {
		for _, p := range s.Decide(fmt.Sprint(i), "", 2).Placements {
			tokens = append(tokens, p.Token)
		}
	}
	var wg sync.WaitGroup
	for _, tk := range tokens {
		wg.Add(1)
		go func(tk string) { defer wg.Done(); _, _ = s.Event(tk, "click") }(tk)
	}
	wg.Wait()
	for _, r := range s.Report() {
		if r.Spend > r.DailyBudget {
			t.Fatalf("%s overspent %d > %d", r.ID, r.Spend, r.DailyBudget)
		}
	}
}

func TestAttributionClickThenViewThenNone(t *testing.T) {
	s := New()
	p := s.Decide("a", "Edibles", 1).Placements[0]
	_, _ = s.Event(p.Token, "impression")
	if r, _ := s.Purchase("o1", "a", p.Product.ID); r.Via != "view" {
		t.Fatalf("view: %+v", r)
	}
	_, _ = s.Event(p.Token, "click")
	if r, _ := s.Purchase("o2", "a", p.Product.ID); r.Via != "click" {
		t.Fatalf("click: %+v", r)
	}
	if r, _ := s.Purchase("o2", "a", p.Product.ID); r.Status != "duplicate" {
		t.Fatalf("dup: %+v", r)
	}
	if r, _ := s.Purchase("o3", "stranger", p.Product.ID); r.Status != "unattributed" {
		t.Fatalf("none: %+v", r)
	}
}

func TestPacingKeepsAdsRunningLater(t *testing.T) {
	off, on := Day(false, 1), Day(true, 1)
	later := 0
	for i := range on {
		if on[i].Spend > on[i].Budget || off[i].Spend > off[i].Budget {
			t.Fatal("overspent")
		}
		if on[i].LastHour > off[i].LastHour {
			later++
		}
	}
	if later < 3 {
		t.Fatalf("pacing extended only %d campaigns: %+v %+v", later, off, on)
	}
}
