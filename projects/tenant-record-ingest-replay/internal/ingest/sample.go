package ingest

import (
	"fmt"
	"math/rand"
)

type feed struct {
	tenant, code, display, unit string
	n                           int
	lo, hi                      float64
}

var feeds = []feed{
	{"cedar-clinics", "2345-7", "Glucose", "mg/dL", 420, 70, 190},
	{"cedar-clinics", "4548-4", "HbA1c", "%", 260, 4.8, 8.9},
	{"cedar-clinics", "GLU-SER", "Glucose SerPl", "mmol/L", 140, 3.9, 10.5},
	{"lumen-cardiology", "2093-3", "Cholesterol", "mg/dL", 300, 130, 260},
	{"lumen-cardiology", "CHOL-T", "Total cholesterol", "mmol/L", 90, 3.4, 6.8},
	{"harbor-exchange", "718-7", "Hemoglobin", "g/dL", 500, 11, 17},
	{"harbor-exchange", "HGB", "Haemoglobin", "g/L", 180, 105, 170},
	{"harbor-exchange", "KREA", "S-Kreatinin", "umol/L", 110, 50, 130},
	{"atlas-research", "2160-0", "Creatinine", "mg/dL", 200, 0.6, 1.6},
	{"atlas-research", "SUGAR-3MO", "3-month average sugar marker", "%", 60, 5, 8.5},
}

// Sample returns an invented morning of lab results, with the faults real feeds have.
func Sample() []Record {
	r := rand.New(rand.NewSource(11))
	var out []Record
	n := 0
	for _, f := range feeds {
		for i := 0; i < f.n; i++ {
			n++
			rec := Record{Tenant: f.tenant, SourceID: fmt.Sprintf("obs-%05d", n), Version: 1, Patient: fmt.Sprintf("pt-%04d", r.Intn(900)),
				Code: f.code, Display: f.display, Unit: f.unit, Value: fmt.Sprintf("%.1f", f.lo+r.Float64()*(f.hi-f.lo)),
				Observed: fmt.Sprintf("2026-%02d-%02d", 1+r.Intn(5), 1+r.Intn(28))}
			switch {
			case n%97 == 0:
				rec.Patient = ""
			case n%131 == 0:
				rec.Value = "see note"
			case n%173 == 0:
				rec.Observed = "2031-01-01"
			}
			out = append(out, rec)
			if n%23 == 0 {
				out = append(out, rec)
			}
		}
	}
	return out
}
