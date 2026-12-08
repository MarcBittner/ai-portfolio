package ledger

import (
	"os"
	"path/filepath"
	"testing"
)

func seeded(t *testing.T) (*Store, Snapshot) {
	t.Helper()
	s, err := OpenStore(filepath.Join(t.TempDir(), "l.log"))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { s.Close() })
	snap, err := Seed(s)
	if err != nil {
		t.Fatal(err)
	}
	return s, snap
}

func TestSeedShape(t *testing.T) {
	s, _ := seeded(t)
	if s.Len() != 4363 || s.Bytes() != 215305 {
		t.Fatalf("entries=%d bytes=%d", s.Len(), s.Bytes())
	}
}

func TestReplayExactNumbers(t *testing.T) {
	s, snap := seeded(t)
	all, err := s.Scan()
	if err != nil {
		t.Fatal(err)
	}
	r := Run(all, AsOf)
	want := []struct {
		id      uint32
		bal, er int64
		tier    string
	}{
		{MemberDrift, 800, 800, "base"},
		{MemberDup, 1900, 1900, "silver"},
		{MemberOrphan, 1500, 1500, "silver"},
		{MemberMissed, 1300, 700, "base"},
		{3101, 0, 0, "base"},
		{3102, 800, 800, "base"},
		{3103, 1000, 1000, "silver"},
		{3104, 200, 6000, "gold"},
		{3105, 1000, 1000, "silver"},
	}
	for _, w := range want {
		m := r.Members[w.id]
		if m.Balance != w.bal || m.Earned365 != w.er || m.Tier != w.tier {
			t.Errorf("member %d: got %d/%d/%s want %d/%d/%s", w.id, m.Balance, m.Earned365, m.Tier, w.bal, w.er, w.tier)
		}
	}
	if snap[MemberDrift].Balance != 1100 {
		t.Errorf("stored drift balance %d", snap[MemberDrift].Balance)
	}
	if len(r.Members[MemberDup].Duplicates) != 1 || len(r.Members[MemberOrphan].Orphans) != 1 || len(r.Members[MemberMissed].MissedExpiry) != 1 {
		t.Error("seeded defects not detected by replay")
	}
	for _, id := range r.IDs() {
		m := r.Members[id]
		if id != MemberDup && id != MemberOrphan && id != MemberMissed &&
			(len(m.Duplicates)+len(m.Orphans)+len(m.MissedExpiry) > 0 || m.Overdraft > 0) {
			t.Errorf("member %d has an unseeded defect", id)
		}
	}
}

func TestBurnDrainsSoonestExpiringFirst(t *testing.T) {
	es := []Entry{
		{ID: 1, Day: 10, Kind: Earn, Member: 1, Points: 500, Key: "a"},
		{ID: 2, Day: 20, Kind: Earn, Member: 1, Points: 500, Key: "b"},
		{ID: 3, Day: 30, Kind: Burn, Member: 1, Points: -600},
		{ID: 4, Day: 10 + ExpiryDays, Kind: Expire, Member: 1, Points: 0, Ref: 1},
	}
	r := Run(es, 100)
	if r.Members[1].Balance != 400 || r.Members[1].Overdraft != 0 {
		t.Fatalf("%+v", r.Members[1])
	}
	if len(r.Members[1].MissedExpiry) != 0 {
		t.Fatal("lot 1 was fully burned first, nothing should be left to expire")
	}
}

func TestOverdraftIsCounted(t *testing.T) {
	es := []Entry{
		{ID: 1, Day: 0, Kind: Earn, Member: 1, Points: 100, Key: "a"},
		{ID: 2, Day: 400, Kind: Burn, Member: 1, Points: -100},
	}
	r := Run(es, 500)
	if r.Members[1].Overdraft != 100 {
		t.Fatalf("burn after expiry should be a 100-point shortfall, got %d", r.Members[1].Overdraft)
	}
}

func TestReverseMustMatch(t *testing.T) {
	es := []Entry{
		{ID: 1, Day: 0, Kind: Earn, Member: 1, Points: 100, Key: "a"},
		{ID: 2, Day: 1, Kind: Reverse, Member: 1, Points: -90, Ref: 1},
		{ID: 3, Day: 1, Kind: Reverse, Member: 2, Points: -100, Ref: 1},
	}
	r := Run(es, 10)
	if len(r.Members[1].Orphans) != 1 || len(r.Members[2].Orphans) != 1 || r.Members[1].Balance != 100 {
		t.Fatalf("wrong amount and wrong member must both be ignored: %+v %+v", r.Members[1], r.Members[2])
	}
}

func TestTierBoundaries(t *testing.T) {
	for n, want := range map[int64]string{0: "base", 999: "base", 1000: "silver", 4999: "silver", 5000: "gold", 15000: "platinum"} {
		if got := TierFor(n); got != want {
			t.Errorf("%d: %s want %s", n, got, want)
		}
	}
}

func TestStoreRoundTripAndCorruption(t *testing.T) {
	path := filepath.Join(t.TempDir(), "l.log")
	s, err := OpenStore(path)
	if err != nil {
		t.Fatal(err)
	}
	defer s.Close()
	in := Entry{Day: 5, Kind: Earn, Member: 9, Points: 123, Key: "k-1"}
	got, err := s.Append(in)
	if err != nil || got.ID != 1 {
		t.Fatal(err, got)
	}
	out, err := s.Scan()
	if err != nil || len(out) != 1 || out[0] != got {
		t.Fatalf("%v %+v", err, out)
	}
	raw, _ := os.ReadFile(path)
	raw[len(raw)-1] ^= 0xff
	if _, _, err := decode(raw); err != ErrCorrupt {
		t.Fatalf("flipped byte must fail the checksum, got %v", err)
	}
}
