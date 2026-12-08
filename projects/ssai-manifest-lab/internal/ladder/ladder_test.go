package ladder

import (
	"testing"

	"ssailab/internal/hls"
)

func TestDropsRedundantRungs(t *testing.T) {
	r := Analyze(hls.Content, 2, 0.02)
	drop := map[string]bool{}
	for _, row := range r.Rows {
		if !row.Keep {
			drop[row.Name] = true
		}
	}
	if len(drop) != 2 || !drop["720p-3500"] || !drop["1080p-6500"] {
		t.Fatalf("dropped %v", drop)
	}
	if r.CostAfter >= r.CostBefore || r.VMAFAfter > r.VMAFBefore || r.VMAFBefore-r.VMAFAfter > 1 {
		t.Fatalf("%+v", r)
	}
}

func TestNothingDroppedAtZeroThreshold(t *testing.T) {
	r := Analyze(hls.Content, 0, 0.02)
	if r.CostAfter != r.CostBefore {
		t.Fatalf("%+v", r)
	}
}

func TestGBPerHour(t *testing.T) {
	if g := gbPerHour(8000); g < 3.5999 || g > 3.6001 {
		t.Fatalf("%v", g)
	}
}
