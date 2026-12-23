package recon

import "fmt"

const (
	Month  = "2026-11"
	Cutoff = "2026-11-28"
)

// Sample is an invented month with one of each kind of break planted in it.
func Sample() ([]Installment, []Line, []Payout) {
	var books []Installment
	var lines []Line
	amounts := []int64{2499, 3750, 1875, 6225, 4100, 2999, 5480, 1625, 8350, 3325}
	payoutIDs := []string{"PO-1106", "PO-1113", "PO-1120", "PO-1130"}
	paidOn := []string{"2026-11-06", "2026-11-13", "2026-11-20", "2026-11-30"}
	net := make([]int64, len(payoutIDs))
	id := int64(0)

	line := func(p int, ref, kind string, gross, fee int64, on string) {
		id++
		lines = append(lines, Line{ID: id, PayoutID: payoutIDs[p], Ref: ref, Kind: kind, Gross: gross, Fee: fee, ProcessedOn: on})
		if kind == "refund" {
			net[p] -= gross
		} else {
			net[p] += gross - fee
		}
	}

	for n := 0; n < 64; n++ {
		day := 1 + n*27/61
		if n >= 61 {
			day = 28 + n - 61
		}
		on := fmt.Sprintf("%s-%02d", Month, day)
		ref := fmt.Sprintf("ORD-%d-%d", 20400+n*7, 1+n%4)
		amt := amounts[(n*3)%len(amounts)]
		p := min((day-1)/7, 3)
		inBooks := n != 23
		if inBooks {
			books = append(books, Installment{Ref: ref, ChargedOn: on, Amount: amt, Refunded: n == 5})
		}
		switch {
		case n >= 61, n == 40: // not yet paid out; 40 never arrives
		case n == 11:
			line(p, ref, "charge", amt, Fee(amt)+45, on)
		case n == 31:
			line(p, ref, "charge", amt-500, Fee(amt-500), on)
		case n == 47:
			line(p, ref, "charge", amt, Fee(amt), on)
			line(p, ref, "charge", amt, Fee(amt), on)
		default:
			line(p, ref, "charge", amt, Fee(amt), on)
		}
		if n == 5 || n == 52 {
			line(p, ref, "refund", amt, 0, on)
		}
	}

	var payouts []Payout
	for i, pid := range payoutIDs {
		bank := net[i]
		if i == 2 {
			bank -= 1800
		}
		payouts = append(payouts, Payout{ID: pid, PaidOn: paidOn[i], Net: net[i], Bank: bank})
	}
	return books, lines, payouts
}
