// Package sample holds the invented billing run the desk opens with.
package sample

import (
	_ "embed"
	"encoding/json"
	"time"

	"billingrecovery/internal/recovery"
)

var (
	//go:embed invoices.csv
	Invoices string
	//go:embed worker.log
	Log string
	//go:embed processor.csv
	Export string
	//go:embed later.json
	later []byte
)

func Files() (recovery.Files, error) {
	f := recovery.Files{
		Sample:        true,
		ExportThrough: time.Date(2026, 12, 1, 3, 0, 0, 0, time.UTC),
		Settings: recovery.Settings{Now: time.Date(2026, 12, 1, 8, 30, 0, 0, time.UTC),
			KeyLifeHours: 24, ExportLagMin: 20, RefundLimitMain: 500},
	}
	var err error
	if f.Invoices, err = recovery.ParseInvoices(Invoices); err != nil {
		return f, err
	}
	if f.Calls, f.Notes, err = recovery.ParseLog(Log); err != nil {
		return f, err
	}
	if f.Charges, err = recovery.ParseCharges(Export); err != nil {
		return f, err
	}
	var more struct {
		Charges []struct {
			recovery.Charge
			Created time.Time `json:"created_at"`
		} `json:"charges"`
		Refunds   map[string]int64 `json:"refunds"`
		Declining []string         `json:"declining"`
	}
	if err = json.Unmarshal(later, &more); err != nil {
		return f, err
	}
	for _, c := range more.Charges {
		c.Charge.At = c.Created
		f.Later = append(f.Later, c.Charge)
	}
	f.LaterRefunds, f.Declining = more.Refunds, more.Declining
	return f, nil
}
