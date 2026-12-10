package fleet

import (
	"fmt"
	"sort"

	"multi-provider-gpu-fleet-console/internal/authz"
)

type RawAlert struct {
	Cluster    string
	Node       string
	Signal     string
	MinutesAgo int
}

type Page struct {
	ID       string         `json:"id"`
	Cluster  string         `json:"cluster"`
	Node     string         `json:"node"`
	Severity string         `json:"severity"`
	Cause    string         `json:"cause"`
	Advice   string         `json:"advice"`
	Count    int            `json:"count"`
	Signals  map[string]int `json:"signals"`
	First    int            `json:"firstMinutesAgo"`
	Handled  bool           `json:"handled"`
}

func seedAlerts() []RawAlert {
	var out []RawAlert
	add := func(cluster, node, signal string, n, start int) {
		for i := 0; i < n; i++ {
			out = append(out, RawAlert{cluster, node, signal, start - i})
		}
	}
	add("hyperscaler-central", "hyperscaler-central-n3", "gpu_xid_79", 6, 52)
	add("hyperscaler-central", "hyperscaler-central-n3", "node_not_ready", 14, 50)
	add("hyperscaler-central", "hyperscaler-central-n3", "pod_evicted", 8, 48)
	add("hyperscaler-central", "hyperscaler-central-n3", "metrics_scrape_failed", 19, 49)
	add("marketplace-east", "marketplace-east-n4", "gpu_utilization_zero", 21, 44)
	add("marketplace-east", "marketplace-east-n4", "job_no_progress", 9, 30)
	add("neocloud-eu", "neocloud-eu-n2", "gpu_thermal_throttle", 17, 120)
	add("quartz-serving", "quartz-serving-n2", "gpu_thermal_throttle", 4, 15)
	return out
}

// classify names one cause for everything a node reported, strongest evidence first.
func classify(s map[string]int) (severity, cause, advice string) {
	switch {
	case s["gpu_xid_79"] > 0:
		return "page", "A GPU dropped off the PCIe bus; the other signals follow from it",
			"Cordon the node so nothing new lands on it, then open a hardware ticket with the provider."
	case s["gpu_utilization_zero"] > 0 && s["job_no_progress"] > 0:
		return "page", "A job is holding 8 GPUs and has stopped making progress",
			"Cordon the node, restart the job from its last checkpoint, check the data loader."
	case s["gpu_thermal_throttle"] > 0:
		return "ticket", "GPUs are slowing down from heat", "No page. File a ticket for the provider to check cooling."
	}
	return "ticket", "Unclassified signals", "Review during working hours."
}

func (w *World) pages(org string) ([]Page, int) {
	owned := map[string]bool{}
	for _, c := range w.clusters {
		if c.Org == org {
			owned[c.ID] = true
		}
	}
	by := map[string]*Page{}
	total := 0
	for _, a := range w.raw {
		if !owned[a.Cluster] {
			continue
		}
		total++
		pg := by[a.Node]
		if pg == nil {
			pg = &Page{ID: "page-" + a.Node, Cluster: a.Cluster, Node: a.Node, Signals: map[string]int{}}
			by[a.Node] = pg
		}
		pg.Count++
		pg.Signals[a.Signal]++
		if a.MinutesAgo > pg.First {
			pg.First = a.MinutesAgo
		}
	}
	out := []Page{}
	for _, pg := range by {
		pg.Severity, pg.Cause, pg.Advice = classify(pg.Signals)
		pg.Handled = w.handled[pg.ID]
		out = append(out, *pg)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Severity != out[j].Severity {
			return out[i].Severity == "page"
		}
		return out[i].Count > out[j].Count
	})
	return out, total
}

func (w *World) Page(p authz.Person, id string) (Page, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	pages, _ := w.pages(p.Org)
	for _, pg := range pages {
		if pg.ID == id {
			return pg, nil
		}
	}
	return Page{}, fmt.Errorf("alert %q %w", id, ErrNotFound)
}

// Cordon stops new work landing on the node behind an alert.
func (w *World) Cordon(p authz.Person, pageID string) error {
	w.mu.Lock()
	defer w.mu.Unlock()
	pages, _ := w.pages(p.Org)
	for _, pg := range pages {
		if pg.ID != pageID {
			continue
		}
		if err := w.require(p, authz.FixNodes, pg.Node); err != nil {
			return err
		}
		c, err := w.cluster(p, pg.Cluster)
		if err != nil {
			return err
		}
		if err := w.client(c).Cordon(pg.Node); err != nil {
			return err
		}
		w.handled[pg.ID] = true
		w.record(p, "cordon node", pg.Node, "ok")
		return nil
	}
	return fmt.Errorf("alert %q %w", pageID, ErrNotFound)
}
