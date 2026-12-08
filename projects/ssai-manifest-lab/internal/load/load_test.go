package load

import (
	"testing"

	"ssailab/internal/hls"
)

func TestRunBothModes(t *testing.T) {
	for _, c := range []*hls.Cache{nil, hls.NewCache()} {
		r := Run("m", c, 200, 4, 8)
		if r.Requests != 800 || r.Errors != 0 || r.P99us < r.P50us {
			t.Fatalf("%+v", r)
		}
	}
}

func TestClamp(t *testing.T) {
	if r := Run("m", nil, 1000000, 1, 1000); r.Sessions != MaxSessions || r.Workers != MaxWorkers {
		t.Fatalf("%+v", r)
	}
}
