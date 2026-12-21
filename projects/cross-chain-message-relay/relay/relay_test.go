package relay

import (
	"errors"
	"testing"
)

func TestIDIgnoresBlock(t *testing.T) {
	a := Message{Src: "a", Dst: "b", Nonce: 1, Sender: "s", Payload: "p", Block: 5}
	b := a
	b.Block = 9
	if a.ID() != b.ID() {
		t.Fatal("a reorg that moves a message to another block must not change its ID")
	}
	b.Payload = "q"
	if a.ID() == b.ID() {
		t.Fatal("changing the payload must change the ID")
	}
}

func TestGatewayRejectsReplayAndTamper(t *testing.T) {
	vs := NewValidators(3)
	gw := NewGateway("b", 2, vs)
	m := Message{Src: "a", Dst: "b", Nonce: 1, Sender: "s", Payload: "p", Block: 1}
	sigs := []Signature{vs[0].Sign(m.ID()), vs[1].Sign(m.ID())}
	if err := gw.Execute(m, sigs); err != nil {
		t.Fatal(err)
	}
	if err := gw.Execute(m, sigs); !errors.Is(err, ErrReplay) {
		t.Fatalf("replay: %v", err)
	}
	m2 := m
	m2.Payload = "other"
	if err := gw.Execute(m2, sigs); !errors.Is(err, ErrQuorum) {
		t.Fatalf("tamper: %v", err)
	}
	if len(gw.Log) != 1 {
		t.Fatalf("log %d", len(gw.Log))
	}
}

func TestGatewayCountsEachValidatorOnce(t *testing.T) {
	vs := NewValidators(3)
	gw := NewGateway("b", 2, vs)
	m := Message{Src: "a", Dst: "b", Nonce: 1, Sender: "s", Payload: "p", Block: 1}
	s := vs[0].Sign(m.ID())
	if err := gw.Execute(m, []Signature{s, s}); !errors.Is(err, ErrQuorum) {
		t.Fatalf("one validator twice must not reach quorum 2: %v", err)
	}
}

func TestReorgDropsOnlyDeepBlocks(t *testing.T) {
	c := NewChain("a")
	m1 := c.Send("b", "s", "1")
	c.Mine(1)
	m2 := c.Send("b", "s", "2")
	c.Mine(1)
	dropped := c.Reorg(2)
	if len(dropped) != 1 || dropped[0].ID() != m2.ID() || !c.Has(m1.ID()) || c.Has(m2.ID()) {
		t.Fatalf("dropped %v", dropped)
	}
}

func TestScenarioOutcomes(t *testing.T) {
	want := map[string]bool{
		"happy-path": true, "flaky-destination": true, "relayer-crash": true, "replay-and-forgery": true,
		"reorg-strong-finality": true, "reorg-weak-finality": false, "validators-down": true,
	}
	for _, s := range Scenarios() {
		res, err := Run(s.Params)
		if err != nil {
			t.Fatalf("%s: %v", s.ID, err)
		}
		if res.AllPass != want[s.ID] {
			t.Errorf("%s: allPass=%v checks=%+v", s.ID, res.AllPass, res.Checks)
		}
	}
}

func TestWeakFinalityFailsOnlyThePhantomCheck(t *testing.T) {
	s, _ := ScenarioByID("reorg-weak-finality")
	res, _ := Run(s.Params)
	for _, c := range res.Checks {
		if c.Pass == (c.Name == "No phantom transfer") {
			t.Errorf("%s pass=%v", c.Name, c.Pass)
		}
	}
	if len(res.Executed) != 1 {
		t.Fatalf("executed %d", len(res.Executed))
	}
}

func TestStrongFinalityExecutesNothing(t *testing.T) {
	s, _ := ScenarioByID("reorg-strong-finality")
	res, _ := Run(s.Params)
	if len(res.Executed) != 0 {
		t.Fatalf("executed %d", len(res.Executed))
	}
}

func TestRetriesBackOffAndDeliverOnce(t *testing.T) {
	s, _ := ScenarioByID("flaky-destination")
	res, _ := Run(s.Params)
	if len(res.Executed) != 3 {
		t.Fatalf("executed %d", len(res.Executed))
	}
	if res.Attempts != 7 {
		t.Fatalf("attempts %d, want 3 messages + 4 injected failures", res.Attempts)
	}
}

func TestCrashRedeliveryIsAbsorbed(t *testing.T) {
	s, _ := ScenarioByID("relayer-crash")
	res, _ := Run(s.Params)
	repeats := 0
	for _, e := range res.Trace {
		if e.Kind == "already-done" {
			repeats++
		}
	}
	if repeats != 3 || len(res.Executed) != 3 {
		t.Fatalf("repeats %d executed %d", repeats, len(res.Executed))
	}
}

func TestValidatorsDownDeadLetters(t *testing.T) {
	s, _ := ScenarioByID("validators-down")
	res, _ := Run(s.Params)
	dead := 0
	for _, e := range res.Trace {
		if e.Kind == "dead-letter" {
			dead++
		}
	}
	if dead != 3 || len(res.Executed) != 0 {
		t.Fatalf("dead %d executed %d", dead, len(res.Executed))
	}
}

func TestAttacksAreRefused(t *testing.T) {
	s, _ := ScenarioByID("replay-and-forgery")
	res, _ := Run(s.Params)
	refused := 0
	for _, e := range res.Trace {
		if e.Kind == "attack-refused" {
			refused++
		}
		if e.Kind == "attack-accepted" {
			t.Fatal("an attack was accepted")
		}
	}
	if refused != 3 {
		t.Fatalf("refused %d", refused)
	}
}

func TestValidateRejectsBadParams(t *testing.T) {
	s, _ := ScenarioByID("happy-path")
	p := s.Params
	p.Threshold = 9
	if _, err := Run(p); err == nil {
		t.Fatal("threshold above validators must be rejected")
	}
}
