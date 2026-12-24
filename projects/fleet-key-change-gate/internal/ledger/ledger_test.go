package ledger

import (
	"math/rand"
	"testing"
	"time"
)

var t0 = time.Date(2026, 3, 2, 12, 0, 0, 0, time.UTC)

// The sender keeps the truth: which numbers were written, delivered and dropped.
// Deliveries are lost, repeated and shuffled on the way.
func TestLedgerEqualsTheSendersTruth(t *testing.T) {
	for seed := int64(0); seed < 300; seed++ {
		r := rand.New(rand.NewSource(seed))
		written := int64(1 + r.Intn(400))
		delivered, dropped := map[int64]bool{}, map[int64]bool{}
		var deliveries [][]int64
		for seq := int64(1); seq <= written; {
			n := min(int64(1+r.Intn(12)), written-seq+1)
			var part []int64
			for i := int64(0); i < n; i++ {
				part = append(part, seq+i)
			}
			seq += n
			switch r.Intn(10) {
			case 0:
			case 1, 2:
				for _, s := range part {
					dropped[s] = true
				}
			case 3:
				deliveries = append(deliveries, part, part)
			default:
				deliveries = append(deliveries, part)
			}
		}
		r.Shuffle(len(deliveries), func(i, j int) { deliveries[i], deliveries[j] = deliveries[j], deliveries[i] })

		var s Stream
		s.SetHead(written)
		seen, repeats := int64(0), int64(0)
		for _, d := range deliveries {
			for _, seq := range d {
				seen++
				if delivered[seq] {
					repeats++
				}
				delivered[seq] = true
			}
			s.Receive(d)
		}
		for seq := range dropped {
			s.DeclareLost(Span{seq, seq})
		}

		missing := s.Missing()
		for seq := int64(1); seq <= written; seq++ {
			if s.Received.Has(seq) != delivered[seq] {
				t.Fatalf("seed %d: %d received=%v, truth %v", seed, seq, s.Received.Has(seq), delivered[seq])
			}
			if s.LostRecords().Has(seq) != dropped[seq] {
				t.Fatalf("seed %d: %d lost=%v, truth %v", seed, seq, s.LostRecords().Has(seq), dropped[seq])
			}
			if missing.Has(seq) != (!delivered[seq] && !dropped[seq]) {
				t.Fatalf("seed %d: %d missing=%v is wrong", seed, seq, missing.Has(seq))
			}
		}
		if s.Received.Count() != int64(len(delivered)) || s.Duplicates != repeats {
			t.Fatalf("seed %d: %d received, %d repeats; truth %d and %d", seed, s.Received.Count(), s.Duplicates, len(delivered), repeats)
		}
	}
}

func book() *Book {
	b := NewBook()
	b.Expect("mesa-04", 6*time.Second)
	return b
}

func batch(sent time.Time, head int64, lost []Lost, seqs ...int64) Batch {
	b := Batch{Sensor: "mesa-04", SentAt: sent, Heads: map[string]int64{"dns": head}, Lost: lost}
	for _, s := range seqs {
		b.Records = append(b.Records, Record{Stream: "dns", Seq: s, At: t0.Add(time.Duration(s) * time.Second)})
	}
	return b
}

func at(s int) time.Time { return t0.Add(time.Duration(s) * time.Second) }

func TestGapClosesOnlyByTheRecordsThemselves(t *testing.T) {
	b := book()
	b.Accept(at(3), batch(at(3), 3, nil, 1, 2, 3))
	b.Tick(at(5))
	if len(b.Gaps) != 0 {
		t.Fatal("a gap opened while the sensor was on time")
	}
	b.Tick(at(12))
	if len(b.Gaps) != 1 || b.Gaps[0].State != Open || b.Gaps[0].From != 4 {
		t.Fatalf("want one open gap from 4, got %+v", b.Gaps)
	}
	b.Accept(at(20), batch(at(20), 20, nil, 4, 5, 6))
	if b.Gaps[0].State != Draining || b.Gaps[0].To != 20 {
		t.Fatalf("the sensor is back but its records are not: %+v", b.Gaps[0])
	}
	b.Tick(at(21))
	rest := []int64{}
	for s := int64(7); s <= 20; s++ {
		rest = append(rest, s)
	}
	b.Accept(at(22), batch(at(22), 22, nil, append(rest, 21, 22)...))
	g := b.Gaps[0]
	if g.State != LateComplete || g.LostRecords != 0 {
		t.Fatalf("want late, complete, got %+v", g)
	}
	// Sent at 20 and 22 with a six second allowance: 4,5,6 and 7..15 were late.
	if g.LateRecords != 12 {
		t.Fatalf("late records %d, want 12", g.LateRecords)
	}
	if len(b.Gaps) != 1 {
		t.Fatalf("a second gap appeared: %+v", b.Gaps)
	}
}

func TestDeclaredLossKeepsTheExactRange(t *testing.T) {
	b := book()
	b.Accept(at(3), batch(at(3), 3, nil, 1, 2, 3))
	b.Tick(at(12))
	lost := []Lost{{Stream: "dns", Span: Span{4, 9}, FromTime: at(4), ToTime: at(9)}}
	b.Accept(at(12), batch(at(12), 12, lost, 10, 11, 12))
	g := b.Gaps[0]
	if g.State != WithLoss || g.LostRecords != 6 || len(g.Lost) != 1 || g.Lost[0].Span != (Span{4, 9}) {
		t.Fatalf("got %+v", g)
	}
	if !g.Lost[0].FromTime.Equal(at(4)) || !g.Lost[0].ToTime.Equal(at(9)) {
		t.Fatalf("wrong minutes: %+v", g.Lost[0])
	}
	// The same declaration again must not count twice.
	b.Accept(at(13), batch(at(13), 13, lost, 13))
	if n := b.Streams[Key{"mesa-04", "dns"}].LostRecords().Count(); n != 6 || len(b.Gaps) != 1 {
		t.Fatalf("declared twice, counted %d in %d gaps", n, len(b.Gaps))
	}
}

func TestClockErrorDoesNotMakeAGap(t *testing.T) {
	for _, off := range []time.Duration{-4 * time.Minute, 4 * time.Minute} {
		b := book()
		for s := int64(1); s < 60; s++ {
			x := batch(at(int(s)).Add(off), s, nil, s)
			x.Records[0].At = x.Records[0].At.Add(off)
			b.Accept(at(int(s)), x)
			b.Tick(at(int(s)))
		}
		if len(b.Gaps) != 0 {
			t.Fatalf("offset %s made gaps: %+v", off, b.Gaps)
		}
		if d := b.Delay("mesa-04", at(60)); d > 2*time.Second || d < 0 {
			t.Fatalf("offset %s: delay %s", off, d)
		}
	}
}

func TestAHoleInTheNumbersIsAGap(t *testing.T) {
	b := book()
	b.Accept(at(5), batch(at(5), 5, nil, 1, 2, 5))
	if len(b.Gaps) != 1 || b.Gaps[0].From != 3 || b.Gaps[0].To != 4 {
		t.Fatalf("got %+v", b.Gaps)
	}
	b.Accept(at(6), batch(at(6), 6, nil, 6))
	if b.Gaps[0].State != Draining || len(b.Gaps) != 1 {
		t.Fatalf("closed without its records: %+v", b.Gaps)
	}
	b.Accept(at(7), batch(at(7), 6, nil, 3, 4))
	if b.Gaps[0].State != LateComplete {
		t.Fatalf("got %+v", b.Gaps[0])
	}
}

// A sensor that slept says "from now on I am quick" before its waiting evidence arrives.
func TestAShorterSilenceCountsFromTheNextEvidence(t *testing.T) {
	b := book()
	b.Expect("mesa-04", 270*time.Second)
	b.Accept(at(3), batch(at(3), 3, nil, 1, 2, 3))
	b.Expect("mesa-04", 7*time.Second)
	b.Tick(at(100))
	if len(b.Gaps) != 0 {
		t.Fatalf("a promise about the future opened a gap about the past: %+v", b.Gaps)
	}
	b.Accept(at(101), batch(at(101), 4, nil, 4))
	b.Tick(at(110))
	if len(b.Gaps) != 1 {
		t.Fatal("the shorter silence never took effect")
	}
}

// Oldest first: what is still in the spool is on its way, not missing from the middle.
func TestABacklogOnItsWayIsNotAGap(t *testing.T) {
	b := book()
	b.Expect("mesa-04", 270*time.Second)
	b.Accept(at(100), batch(at(100), 90, nil, 1, 2, 3))
	b.Accept(at(101), batch(at(101), 90, nil, 4, 5, 6))
	if len(b.Gaps) != 0 {
		t.Fatalf("%+v", b.Gaps[0])
	}
	if n := b.Streams[Key{"mesa-04", "dns"}].Missing().Count(); n != 84 {
		t.Fatalf("the ledger has to know that 84 records are still out, not %d", n)
	}
	b.Accept(at(102), batch(at(102), 90, nil, 10))
	if len(b.Gaps) != 1 || b.Gaps[0].From != 7 || b.Gaps[0].To != 9 {
		t.Fatalf("a real hole: %+v", b.Gaps)
	}
}
