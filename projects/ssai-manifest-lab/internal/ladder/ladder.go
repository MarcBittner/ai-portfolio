// Package ladder drops encode rungs that buy less than a just-noticeable quality gain and prices the CDN effect.
package ladder

import (
	"fmt"
	"math"

	"ssailab/internal/hls"
)

type Row struct {
	Name   string  `json:"name"`
	Kbps   int     `json:"kbps"`
	VMAF   float64 `json:"vmaf"`
	Share  float64 `json:"share"`
	Keep   bool    `json:"keep"`
	MoveTo string  `json:"moveTo,omitempty"`
	Reason string  `json:"reason"`
}

type Report struct {
	Rows        []Row   `json:"rows"`
	MinGain     float64 `json:"minGain"`
	USDPerGB    float64 `json:"usdPerGB"`
	CostBefore  float64 `json:"costBefore"`
	CostAfter   float64 `json:"costAfter"`
	SavingPct   float64 `json:"savingPct"`
	VMAFBefore  float64 `json:"vmafBefore"`
	VMAFAfter   float64 `json:"vmafAfter"`
	DroppedKbps []int   `json:"-"`
}

// gbPerHour converts a bitrate in kbps to gigabytes streamed in one hour.
func gbPerHour(kbps float64) float64 { return kbps * 1000 * 3600 / 8 / 1e9 }

// Analyze walks the ladder upwards; a rung is dropped when its VMAF gain over the last kept rung is below minGain,
// and its viewers are assumed to move down to that kept rung.
func Analyze(rs []hls.Rendition, minGain, usdPerGB float64) Report {
	rep := Report{MinGain: minGain, USDPerGB: usdPerGB}
	lastKept := -1
	dest := make([]int, len(rs))
	for i, r := range rs {
		row := Row{Name: r.Name, Kbps: r.Kbps, VMAF: r.VMAF, Share: r.Share, Keep: true, Reason: "first rung"}
		if lastKept >= 0 {
			gain := r.VMAF - rs[lastKept].VMAF
			if gain < minGain {
				row.Keep = false
				row.MoveTo = rs[lastKept].Name
				row.Reason = fmt.Sprintf("+%.1f VMAF over %s for +%d kbps", gain, rs[lastKept].Name, r.Kbps-rs[lastKept].Kbps)
			} else {
				row.Reason = fmt.Sprintf("+%.1f VMAF over %s", gain, rs[lastKept].Name)
			}
		}
		if row.Keep {
			lastKept = i
		}
		dest[i] = lastKept
		rep.Rows = append(rep.Rows, row)
	}
	var before, after, vb, va, sh []float64
	for i, r := range rs {
		d := rs[dest[i]]
		before = append(before, r.Share*gbPerHour(float64(r.Kbps)))
		after = append(after, r.Share*gbPerHour(float64(d.Kbps)))
		vb = append(vb, r.Share*r.VMAF)
		va = append(va, r.Share*d.VMAF)
		sh = append(sh, r.Share)
	}
	scale := 1000 * usdPerGB / 100
	rep.CostBefore = round(fsum(before)*scale, 2)
	rep.CostAfter = round(fsum(after)*scale, 2)
	rep.SavingPct = round((1-rep.CostAfter/rep.CostBefore)*100, 1)
	rep.VMAFBefore = round(fsum(vb)/fsum(sh), 2)
	rep.VMAFAfter = round(fsum(va)/fsum(sh), 2)
	return rep
}

func fsum(xs []float64) float64 {
	var s, c float64
	for _, x := range xs {
		y := x - c
		t := s + y
		c = (t - s) - y
		s = t
	}
	return s
}

func round(x float64, d int) float64 { p := math.Pow(10, float64(d)); return math.Round(x*p) / p }
