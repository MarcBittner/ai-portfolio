package cp

type Snapshot struct {
	Tick     int                 `json:"tick"`
	Clusters []Cluster           `json:"clusters"`
	Stages   []Stage             `json:"stages"`
	Freights []Freight           `json:"freights"`
	Audit    []Audit             `json:"audit"`
	Meter    MeterStats          `json:"meter"`
	Invoice  Invoice             `json:"invoice"`
	Rates    map[string]int64    `json:"rates"`
	Regions  map[string][]string `json:"regions"`
}

func (w *World) Snapshot() Snapshot {
	inv, st := w.Invoice(), w.Stats()
	w.mu.Lock()
	defer w.mu.Unlock()
	s := Snapshot{Tick: w.Tick, Meter: st, Invoice: inv, Rates: Rates, Regions: Regions, Audit: append([]Audit{}, w.Audit...)}
	if len(s.Audit) > 40 {
		s.Audit = s.Audit[len(s.Audit)-40:]
	}
	for _, c := range w.Clusters {
		s.Clusters = append(s.Clusters, *c)
	}
	for _, x := range w.Stages {
		s.Stages = append(s.Stages, *x)
	}
	for _, f := range w.Freights {
		s.Freights = append(s.Freights, *f)
	}
	return s
}
