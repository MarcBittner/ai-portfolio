package fleet

import "math"

const (
	nodeGPUs    = 4
	nodeBusyKW  = 2.8
	nodeIdleKW  = 0.5
	reserveFrac = 0.20
	// Continuous draw is held to this share of the existing service rating.
	serviceFrac = 0.80
)

var outdoorC = [24]float64{14, 13, 13, 12, 12, 13, 15, 17, 20, 22, 24, 26, 27, 28, 29, 29, 28, 26, 23, 21, 19, 17, 16, 15}

type Hour struct {
	Hour        int     `json:"hour"`
	BuildingKW  float64 `json:"buildingKW"`
	ComputeKW   float64 `json:"computeKW"`
	CoolingKW   float64 `json:"coolingKW"`
	GridKW      float64 `json:"gridKW"`
	BatteryKW   float64 `json:"batteryKW"` // positive: discharging
	SoCKWh      float64 `json:"socKWh"`
	ShortfallKW float64 `json:"shortfallKW"`
}

func (s *Site) LimitKW() float64    { return s.ServiceKW * serviceFrac }
func (s *Site) ReserveKWh() float64 { return s.BatteryKWh * reserveFrac }

func (s *Site) outdoor(h int) float64 {
	t := outdoorC[h%24]
	if s.HeatWave {
		t += 13
	}
	return t
}

func (s *Site) cooling(itKW float64, h int) float64 {
	f := 0.08 + 0.012*math.Max(0, s.outdoor(h)-18)
	if s.PumpFault {
		f *= 4
	}
	return itKW * f
}

// step runs one hour of the site's power balance from a given battery charge.
func (s *Site) step(h int, soc float64, busy, idle int) Hour {
	r := Hour{Hour: h % 24, BuildingKW: s.Building[h%24]}
	if s.Surge {
		r.BuildingKW += 30
	}
	r.ComputeKW = float64(busy)*nodeBusyKW + float64(idle)*nodeIdleKW
	r.CoolingKW = s.cooling(r.ComputeKW, h)
	total := r.BuildingKW + r.ComputeKW + r.CoolingKW
	if over := total - s.LimitKW(); over > 0 {
		out := math.Min(over, math.Min(s.BatteryKW, math.Max(0, soc-s.ReserveKWh())))
		r.BatteryKW, r.ShortfallKW = out, over-out
		r.GridKW = s.LimitKW()
	} else {
		in := math.Min(-over, math.Min(s.BatteryKW, s.BatteryKWh-soc))
		r.BatteryKW = -in
		r.GridKW = total + in
	}
	r.SoCKWh = soc - r.BatteryKW
	return r
}
