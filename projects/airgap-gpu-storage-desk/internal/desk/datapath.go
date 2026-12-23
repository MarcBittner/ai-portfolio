package desk

import (
	"fmt"
	"math"
)

// Model constants: MB/s per NFS connection per node, and per node NIC at each MTU.
const (
	perConn  = 300
	nicJumbo = 1200
	nicSmall = 700
)

type Path struct {
	Volume     string  `json:"volume"`
	NeedMBps   int     `json:"needMBps"`
	GotMBps    int     `json:"gotMBps"`
	ClientCap  int     `json:"clientCapMBps"`
	NetworkCap int     `json:"networkCapMBps"`
	ClientMs   float64 `json:"clientMs"`
	NetworkMs  float64 `json:"networkMs"`
	StorageMs  float64 `json:"storageMs"`
	Exported   bool    `json:"exported"`
	Short      bool    `json:"short"`
}

func ms(v float64) float64 { return math.Round(v*100) / 100 }

func wait(want, limit int) float64 {
	if limit <= 0 || want <= limit {
		return 0
	}
	return 8 * (float64(want)/float64(limit) - 1)
}

func (c *Cluster) paths() []Path {
	nic := nicJumbo
	if c.LiveMTU < 9000 {
		nic = nicSmall
	}
	out := []Path{}
	offered, total := []int{}, 0
	for _, k := range c.Git.Claims {
		v := c.volume(k.Name)
		if v == nil {
			continue
		}
		p := Path{Volume: k.Name, NeedMBps: k.NeedMBps, ClientCap: v.Nodes * v.Nconnect * perConn, NetworkCap: v.Nodes * nic, Exported: v.Exported}
		o := 0
		if v.Exported {
			o = min(k.PushMBps, p.ClientCap, p.NetworkCap)
			if v.QoSMBps > 0 {
				o = min(o, v.QoSMBps)
			}
			p.ClientMs = ms(0.2 + wait(k.NeedMBps, p.ClientCap))
			p.NetworkMs = ms(0.15 + wait(k.NeedMBps, p.NetworkCap))
		}
		out = append(out, p)
		offered, total = append(offered, o), total+o
	}
	util := float64(total) / float64(c.ArrayMBps)
	for i := range out {
		got := offered[i]
		if util > 1 {
			got = int(float64(got) / util)
		}
		out[i].GotMBps = got
		if out[i].Exported {
			out[i].StorageMs = ms(0.5 / (1 - math.Min(util, 0.95)))
		}
		out[i].Short = got < out[i].NeedMBps
	}
	return out
}

type Finding struct {
	Volume string `json:"volume"`
	Layer  string `json:"layer"`
	Why    string `json:"why"`
	Fix    string `json:"fix"`
	Edit   *Edit  `json:"edit,omitempty"`
}

// diagnose blames the first layer on the path that cannot carry what the job needs.
func (c *Cluster) diagnose(paths []Path) []Finding {
	out := []Finding{}
	claim := map[string]Claim{}
	for _, k := range c.Git.Claims {
		claim[k.Name] = k
	}
	for _, p := range paths {
		if !p.Short {
			continue
		}
		f := Finding{Volume: p.Volume}
		switch {
		case !p.Exported:
			f.Layer, f.Why, f.Fix = "storage", "the export was deleted on the array, so clients cannot mount it", "Sync restores it"
		case p.ClientCap < p.NeedMBps:
			k := claim[p.Volume]
			f.Layer = "client"
			f.Why = fmt.Sprintf("%d nodes with nconnect=%d can move %d MB/s; the job needs %d", k.Nodes, c.volume(p.Volume).Nconnect, p.ClientCap, p.NeedMBps)
			f.Fix, f.Edit = "Set nconnect=8 on "+k.Class, &Edit{Class: k.Class, Nconnect: 8}
		case p.NetworkCap < p.NeedMBps:
			f.Layer = "network"
			f.Why = fmt.Sprintf("node MTU is %d while the array expects 9000: the links carry %d MB/s; the job needs %d", c.LiveMTU, p.NetworkCap, p.NeedMBps)
			f.Fix, f.Edit = "Set node MTU to 9000", &Edit{MTU: 9000}
		default:
			f.Layer = "storage"
			f.Why = fmt.Sprintf("the array is at its %d MB/s limit and this volume gets %d of the %d it needs", c.ArrayMBps, p.GotMBps, p.NeedMBps)
			f.Fix = "No safe automatic fix: add array capacity or move the volume"
			worst, over := "", 0
			for _, q := range paths {
				if k := claim[q.Volume]; q.GotMBps-k.NeedMBps > over && k.QoSMBps == 0 {
					worst, over = q.Volume, q.GotMBps-k.NeedMBps
				}
			}
			if worst != "" {
				k := claim[worst]
				f.Why += fmt.Sprintf("; %s is taking %d MB/s more than it declared", worst, over)
				f.Fix, f.Edit = fmt.Sprintf("Limit %s to %d MB/s", worst, k.NeedMBps), &Edit{Claim: worst, QoSMBps: k.NeedMBps}
			}
		}
		out = append(out, f)
	}
	return out
}
