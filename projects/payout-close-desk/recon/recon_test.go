package recon

import "testing"

func clearingFromBooks(books []Installment, payouts []Payout) (n int64) {
	for _, i := range books {
		n += i.Amount - Fee(i.Amount)
		if i.Refunded {
			n -= i.Amount
		}
	}
	for _, p := range payouts {
		n -= p.Bank
	}
	return n
}

func TestEveryPlantedBreakIsFoundOnce(t *testing.T) {
	books, lines, payouts := Sample()
	res := Match(books, lines, payouts, Cutoff)
	got := map[string]int{}
	for _, b := range res.Breaks {
		got[b.Kind]++
	}
	for _, kind := range []string{"fee_mismatch", "amount_mismatch", "duplicate_charge", "missing_in_ledger", "missing_at_processor", "refund_not_recorded", "bank_short"} {
		if got[kind] != 1 {
			t.Errorf("%s: found %d, want 1", kind, got[kind])
		}
	}
	if len(res.Breaks) != 7 || len(res.InTransit) != 3 {
		t.Fatalf("breaks %d in transit %d", len(res.Breaks), len(res.InTransit))
	}
}

func TestEntriesBalanceAndClearTheAccount(t *testing.T) {
	books, lines, payouts := Sample()
	res := Match(books, lines, payouts, Cutoff)
	clearing := clearingFromBooks(books, payouts)
	if clearing == res.InTransitTotal() {
		t.Fatal("sample month has nothing to explain")
	}
	for _, b := range res.Breaks {
		var dr, cr int64
		for _, e := range b.Entry {
			dr, cr = dr+e.Debit, cr+e.Credit
		}
		if dr != cr || dr == 0 {
			t.Errorf("%s does not balance: %d/%d", b.ID, dr, cr)
		}
		clearing += b.ClearingEffect()
	}
	if clearing != res.InTransitTotal() {
		t.Fatalf("clearing %d, in transit %d", clearing, res.InTransitTotal())
	}
}

func TestFeeRoundsHalfUp(t *testing.T) {
	for gross, want := range map[int64]int64{1000: 59, 2500: 103, 2499: 102} {
		if got := Fee(gross); got != want {
			t.Errorf("Fee(%d) = %d, want %d", gross, got, want)
		}
	}
}
