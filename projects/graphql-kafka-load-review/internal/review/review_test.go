package review

import (
	"testing"

	"loadreview/internal/sim"
)

func TestEvalGate(t *testing.T) {
	rows, ok := Eval()
	if !ok {
		t.Fatalf("%+v", rows)
	}
}

func TestApplyAllowlist(t *testing.T) {
	c := sim.Scenarios()[0].Start
	for _, bad := range []Changes{{}, {"replicas": 3.0}, {"consumers": 99.0}, {"consumers": 2.5}, {"partition_key": "ssn"}, {"partitions": 6.0}, {"dataloader": "yes"}} {
		if _, err := Apply(c, bad); err == nil {
			t.Fatalf("accepted %v", bad)
		}
	}
	got, err := Apply(c, Changes{"consumers": 6.0, "dataloader": true})
	if err != nil || got.Consumers != 6 || !got.Dataloader {
		t.Fatal(got, err)
	}
}

func TestChangeControl(t *testing.T) {
	sc := sim.Scenarios()[0]
	ch, _ := Rules(sc, sc.Start)
	var l Log
	if _, err := l.Approve(sc, ch, "ana", "Ana", false); err == nil {
		t.Fatal("self approval accepted")
	}
	if _, err := l.Approve(sc, Changes{"consumers": 12.0}, "ana", "bo", false); err == nil {
		t.Fatal("failing change accepted")
	}
	oneWay := Changes{"partitions": 24.0}
	for k, v := range ch {
		oneWay[k] = v
	}
	if _, err := l.Approve(sc, oneWay, "ana", "bo", false); err == nil {
		t.Fatal("one-way change accepted without acknowledgement")
	}
	for i := 0; i < 2; i++ {
		if _, err := l.Approve(sc, ch, "ana", "bo", false); err != nil {
			t.Fatal(err)
		}
	}
	es := l.Entries()
	if !Verify(es) {
		t.Fatal("chain broken")
	}
	es[0].Approver = "eve"
	if Verify(es) {
		t.Fatal("tampering not detected")
	}
}
