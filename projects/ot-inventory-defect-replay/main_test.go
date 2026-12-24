package main

import "testing"

func TestIdentityByMACSurvivesAddressChange(t *testing.T) {
	events := []Event{
		{ID: "a", Kind: "seen", Site: "s", MAC: "m", IP: "10.0.0.1"},
		{ID: "b", Kind: "seen", Site: "s", MAC: "m", IP: "10.0.0.2"},
	}
	for fix, want := range map[bool]int{false: 2, true: 1} {
		got := replay(events, Fixes{StableIdentity: fix})
		if n := len(got[1].Assets); n != want {
			t.Errorf("fix=%v: %d assets, want %d", fix, n, want)
		}
	}
}

func TestRedeliveryAndStaleFirmware(t *testing.T) {
	c := Event{ID: "a", Kind: "connection", Site: "s", MAC: "m", IP: "i"}
	if n := len(replay([]Event{c, c}, Fixes{Idempotent: true})[1].Alerts); n != 1 {
		t.Errorf("redelivery raised %d alerts", n)
	}
	fw := []Event{
		{ID: "n", Kind: "firmware", Site: "s", MAC: "m", IP: "i", Firmware: "4.10", ObservedAt: "2"},
		{ID: "o", Kind: "firmware", Site: "s", MAC: "m", IP: "i", Firmware: "4.2", ObservedAt: "1"},
	}
	if got := replay(fw, Fixes{EventTime: true})[1].Assets[0].Firmware; got != "4.10" {
		t.Errorf("firmware = %s", got)
	}
	if !older("4.2", "4.10") {
		t.Error("4.2 must sort before 4.10")
	}
}
