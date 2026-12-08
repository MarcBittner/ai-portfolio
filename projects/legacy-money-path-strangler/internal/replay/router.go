package replay

import (
	"fmt"
	"strconv"

	"strangler/internal/legacy"
	"strangler/internal/model"
	"strangler/internal/modern"
)

type ChargeView struct {
	Ref    string `json:"ref"`
	Amount string `json:"amount"`
}

type Finding struct {
	ID     string `json:"id"`
	Detail string `json:"detail"`
}

type PayRun struct {
	Mode       string       `json:"mode"`
	ServedBy   string       `json:"served_by"`
	Sends      int          `json:"sends"`
	Charges    []ChargeView `json:"charges"`
	Orders     int          `json:"orders"`
	Findings   []Finding    `json:"findings"`
	ShadowDiff string       `json:"shadow_diff,omitempty"`
}

// PayThrough sends one order `sends` times through the chosen route (legacy, shadow or modern) and reconciles processor charges against orders.
func PayThrough(mode string, o model.Order, sends int) PayRun {
	sends = min(max(sends, 1), 5)
	run := PayRun{Mode: mode, Sends: sends, Orders: 1}
	exp := model.Exponent[o.Currency]
	lg, md := &legacy.Service{}, modern.New()
	for i := 0; i < sends; i++ {
		switch mode {
		case "modern":
			_, _ = md.Pay(o)
		default:
			lg.Pay(o)
			if mode == "shadow" {
				_, _ = md.Pay(o)
			}
		}
	}
	if mode == "modern" {
		run.ServedBy = "new service"
		for _, c := range md.Charges {
			run.Charges = append(run.Charges, ChargeView{c.Ref, model.FormatMinor(c.Amount, exp)})
		}
	} else {
		run.ServedBy = "legacy"
		for _, c := range lg.Charges {
			run.Charges = append(run.Charges, ChargeView{c.Ref, strconv.FormatFloat(c.Amount, 'f', exp, 64)})
		}
	}
	if len(run.Charges) > run.Orders {
		run.Findings = append(run.Findings, Finding{"REC-1", fmt.Sprintf("%d charges of %s on the card for one order %s: refund %d", len(run.Charges), run.Charges[0].Amount, o.Ref, len(run.Charges)-1)})
	}
	if mode == "shadow" && len(md.Charges) != len(lg.Charges) {
		run.ShadowDiff = fmt.Sprintf("legacy charged %d times, the new service would have charged %d: promotion blocked until retries are idempotent in production traffic", len(lg.Charges), len(md.Charges))
	}
	if run.Findings == nil {
		run.Findings = []Finding{}
	}
	return run
}
