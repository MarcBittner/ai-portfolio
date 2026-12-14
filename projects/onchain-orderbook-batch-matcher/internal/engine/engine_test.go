package engine

import (
	"math/rand"
	"testing"
)

func genesis() Genesis {
	g := Genesis{}
	for _, n := range []string{"a", "b", "c", "d"} {
		g[n] = Account{Base: 1000, Quote: 1000000}
	}
	return g
}

func buy(t string, p, q int64) Tx  { return Tx{Type: Place, Trader: t, Side: Buy, Price: p, Qty: q} }
func sell(t string, p, q int64) Tx { return Tx{Type: Place, Trader: t, Side: Sell, Price: p, Qty: q} }

func TestUniformClearingPrice(t *testing.T) {
	e := New(genesis(), 100)
	b := e.ExecuteBlock([]Tx{buy("a", 105, 10), buy("b", 103, 10), sell("c", 100, 10), sell("d", 102, 10)})
	if b.Volume != 20 {
		t.Fatalf("volume %d", b.Volume)
	}
	for _, tr := range b.Trades {
		if tr.Price != b.ClearingPrice {
			t.Fatalf("trade at %d, clearing %d", tr.Price, b.ClearingPrice)
		}
	}
	if err := e.CheckInvariants(); err != nil {
		t.Fatal(err)
	}
}

func TestOrderOfSubmissionInsideBlockDoesNotChangePrice(t *testing.T) {
	txs := []Tx{buy("a", 105, 10), buy("b", 103, 10), sell("c", 100, 10), sell("d", 102, 10)}
	rev := []Tx{txs[3], txs[2], txs[1], txs[0]}
	p1 := New(genesis(), 100).ExecuteBlock(txs).ClearingPrice
	p2 := New(genesis(), 100).ExecuteBlock(rev).ClearingPrice
	if p1 != p2 {
		t.Fatalf("clearing price depends on arrival order: %d vs %d", p1, p2)
	}
}

func TestTimePriorityAtClearingPrice(t *testing.T) {
	e := New(genesis(), 100)
	b := e.ExecuteBlock([]Tx{buy("a", 100, 5), buy("b", 100, 5), sell("c", 100, 5)})
	if len(b.Trades) != 1 || b.Trades[0].Buyer != "a" {
		t.Fatalf("earlier bid must fill first: %+v", b.Trades)
	}
	if o := e.Orders("b"); len(o) != 1 || o[0].Remaining != 5 {
		t.Fatalf("later bid should rest: %+v", o)
	}
}

func TestInsufficientFundsFailsTxNotBlock(t *testing.T) {
	e := New(genesis(), 100)
	b := e.ExecuteBlock([]Tx{buy("a", 1000, 1001), sell("b", 100, 2000), sell("b", 100, 1)})
	if b.Results[0].OK || b.Results[1].OK || !b.Results[2].OK {
		t.Fatalf("results %+v", b.Results)
	}
}

func TestCancelReleasesFunds(t *testing.T) {
	e := New(genesis(), 100)
	b := e.ExecuteBlock([]Tx{buy("a", 90, 10)})
	id := b.Results[0].OrderID
	if r := e.ExecuteBlock([]Tx{{Type: Cancel, Trader: "b", OrderID: id}}).Results[0]; r.OK {
		t.Fatal("another trader cancelled the order")
	}
	if r := e.ExecuteBlock([]Tx{{Type: Cancel, Trader: "a", OrderID: id}}).Results[0]; !r.OK {
		t.Fatal(r.Error)
	}
	if a := e.Accounts()["a"]; a.LockedQuote != 0 {
		t.Fatalf("locked %d", a.LockedQuote)
	}
}

func randomTxs(r *rand.Rand, n int) []Tx {
	names := []string{"a", "b", "c", "d"}
	txs := make([]Tx, n)
	for i := range txs {
		s := Buy
		if r.Intn(2) == 0 {
			s = Sell
		}
		txs[i] = Tx{Type: Place, Trader: names[r.Intn(4)], Side: s, Price: int64(90 + r.Intn(21)), Qty: int64(1 + r.Intn(20))}
	}
	return txs
}

func TestInvariantsHoldUnderRandomLoadAndReplayMatches(t *testing.T) {
	r := rand.New(rand.NewSource(7))
	e := New(genesis(), 100)
	var blocks []Block
	for i := 0; i < 200; i++ {
		blocks = append(blocks, e.ExecuteBlock(randomTxs(r, 30)))
		if err := e.CheckInvariants(); err != nil {
			t.Fatalf("block %d: %v", i+1, err)
		}
	}
	bad, err := Replay(genesis(), 100, blocks)
	if err != nil || bad != 0 {
		t.Fatalf("replay bad=%d err=%v", bad, err)
	}
}

func TestReplayDetectsTamperedLog(t *testing.T) {
	r := rand.New(rand.NewSource(3))
	e := New(genesis(), 100)
	var blocks []Block
	for i := 0; i < 20; i++ {
		blocks = append(blocks, e.ExecuteBlock(randomTxs(r, 20)))
	}
	cp := make([]Block, len(blocks))
	copy(cp, blocks)
	txs := append([]Tx{}, cp[9].Txs...)
	txs[0].Qty++
	cp[9].Txs = txs
	bad, _ := Replay(genesis(), 100, cp)
	if bad != 10 {
		t.Fatalf("first bad height %d, want 10", bad)
	}
}
