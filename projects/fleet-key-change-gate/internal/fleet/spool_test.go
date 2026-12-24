package fleet

import (
	"encoding/json"
	"testing"
	"time"

	"fleetgate/internal/ledger"
)

func write(t *testing.T, s *Spool, n int) {
	t.Helper()
	for range n {
		if err := s.Write(func(next func(string) int64) [][]byte { return makeRecords(time.Now(), next) }); err != nil {
			t.Fatal(err)
		}
	}
}

func lostOf(l []ledger.Lost, stream string) ledger.Set {
	var s ledger.Set
	for _, x := range l {
		if x.Stream == stream {
			s.Add(x.Span)
		}
	}
	return s
}

// Everything ever written is either sent once or declared lost, with no number left over.
func TestSpoolAccountsForEveryRecord(t *testing.T) {
	dir := t.TempDir()
	s, err := OpenSpool(dir, 4<<10)
	if err != nil {
		t.Fatal(err)
	}
	sent, told := map[string]*ledger.Set{"dns": {}, "conn": {}, "ssl": {}}, []ledger.Lost{}
	deliver := func() {
		for {
			p, err := s.Oldest(3)
			if err != nil {
				t.Fatal(err)
			}
			write(t, s, 1) // the sensor goes on writing while a parcel is on its way
			if err := s.Done(p, true); err != nil {
				t.Fatal(err)
			}
			told = append(told, p.Lost...)
			for _, raw := range p.Records {
				var r numbered
				json.Unmarshal(raw, &r)
				if sent[r.Path].Has(r.Seq) {
					t.Fatalf("%s %d sent twice", r.Path, r.Seq)
				}
				sent[r.Path].Add(ledger.Span{From: r.Seq, To: r.Seq})
			}
			if !p.More {
				return
			}
		}
	}
	for round := range 5 {
		write(t, s, 40)
		if s.Size() > s.Limit() {
			t.Fatalf("spool holds %d of %d", s.Size(), s.Limit())
		}
		if round == 2 { // the process dies and starts again
			if s, err = OpenSpool(dir, 4<<10); err != nil {
				t.Fatal(err)
			}
		}
		deliver()
	}
	p, _ := s.Oldest(1000)
	for _, raw := range p.Records {
		var r numbered
		json.Unmarshal(raw, &r)
		sent[r.Path].Add(ledger.Span{From: r.Seq, To: r.Seq})
	}
	told = append(told, p.Lost...)
	if len(told) == 0 {
		t.Fatal("the test never filled the spool")
	}
	for stream, head := range s.Heads() {
		lost := lostOf(told, stream)
		if got := lostOf(s.Dropped(), stream); got.Count() != lost.Count() {
			t.Errorf("%s: dropped %v, told %v", stream, got, lost)
		}
		if n := sent[stream].Count() + lost.Count(); n != head {
			t.Errorf("%s: %d written, %d accounted for", stream, head, n)
		}
	}
}

func TestAFailedTryKeepsTheEvidence(t *testing.T) {
	s, _ := OpenSpool(t.TempDir(), 1<<20)
	write(t, s, 3)
	p, _ := s.Oldest(10)
	s.Done(p, false)
	q, _ := s.Oldest(10)
	if len(p.Records) == 0 || len(p.Records) != len(q.Records) {
		t.Fatal("records left the spool without an accepted batch")
	}
}

func TestBackoffIsSpreadAndLimited(t *testing.T) {
	seen := map[time.Duration]bool{}
	for range 200 {
		d := backoff(9)
		if d < backoffMax/4 || d > backoffMax {
			t.Fatal(d)
		}
		seen[d.Round(100*time.Millisecond)] = true
	}
	if len(seen) < 30 {
		t.Fatalf("200 sensors would come back at only %d different moments", len(seen))
	}
}
