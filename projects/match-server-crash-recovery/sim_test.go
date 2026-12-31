package main

import (
	"io"
	"testing"
)

type conn struct {
	io.Writer
	closed bool
}

func (c *conn) Close() error { c.closed = true; return nil }

func TestPlayerWhoJoinsTwiceStandsInTheMatchOnce(t *testing.T) {
	r, first, second := newRoster(), &conn{}, &conn{}
	r.join(3, first)
	r.join(3, second)
	if r.count() != 1 || !first.closed || second.closed {
		t.Fatalf("seats=%d first closed=%v", r.count(), first.closed)
	}
}

func TestLossIsWhatThePlayerSawAndNoLongerHas(t *testing.T) {
	before := Player{Section: 3, Ammo: 90, Items: [4]int{2, 0, 0, 1}}
	after := Player{Section: 2, Ammo: 96, Items: [4]int{1, 0, 0, 0}}
	want := "1 level section, 6 shots undone, 1 flare, 1 battery"
	if got := lostText(before, after); got != want {
		t.Fatalf("got %q", got)
	}
	if got := lostText(after, after); got != "nothing" {
		t.Fatalf("got %q", got)
	}
}

func TestPriceFollowsTheSaveInterval(t *testing.T) {
	for interval, want := range map[int]float64{1: 1125, 5: 225, 30: 37.5} {
		if got := dollarsPerMillionMatches(writesPerMatch(interval)); got != want {
			t.Fatalf("every %d s: $%v, want $%v", interval, got, want)
		}
	}
}
