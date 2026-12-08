// Package hls builds per-session live HLS playlists with server-side ad insertion and lints them.
package hls

import (
	"fmt"
	"hash/fnv"
	"strings"
)

const (
	TargetDuration = 6
	WindowSegments = 8
	CycleSeconds   = 120
	ContentPerCyc  = 15
	BreakSeconds   = 30.0
	AdSegSeconds   = 5.0
)

type Rendition struct {
	Name   string
	Width  int
	Height int
	Kbps   int
	FPS    float64
	Codec  string
	VMAF   float64
	Share  float64
}

const audio = "mp4a.40.2"

// Content is the origin ladder; Share is the synthetic viewer share per rung.
var Content = []Rendition{
	{"240p-400", 426, 240, 400, 30, "avc1.42c01e", 52, 4},
	{"360p-800", 640, 360, 800, 30, "avc1.4d401f", 66, 9},
	{"540p-1500", 960, 540, 1500, 30, "avc1.4d401f", 78, 18},
	{"720p-2800", 1280, 720, 2800, 30, "avc1.4d401f", 87, 27},
	{"720p-3500", 1280, 720, 3500, 30, "avc1.4d401f", 88.5, 14},
	{"1080p-5000", 1920, 1080, 5000, 30, "avc1.640028", 93.5, 20},
	{"1080p-6500", 1920, 1080, 6500, 30, "avc1.640028", 94.2, 8},
}

var adRungs = map[string]bool{"240p-400": true, "360p-800": true, "540p-1500": true, "720p-2800": true, "1080p-5000": true}

type Device struct {
	MaxHeight int
	MaxKbps   int
}

var Devices = map[string]Device{
	"tv":     {1080, 100000},
	"mobile": {720, 3000},
	"roku":   {1080, 6000},
}

type Ad struct {
	ID  string
	Dur float64
}

type Pod struct {
	ID  string
	Ads []Ad
}

var Pods = []Pod{
	{"pod-a", []Ad{{"cr-101", 15}, {"cr-102", 15}}},
	{"pod-b", []Ad{{"cr-201", 10}, {"cr-202", 10}, {"cr-203", 10}}},
	{"pod-c", []Ad{{"cr-301", 30}}},
	{"pod-d", []Ad{{"cr-401", 15}, {"cr-402", 16}}},
}

func PodFor(session, want string) Pod {
	for _, p := range Pods {
		if p.ID == want {
			return p
		}
	}
	h := fnv.New32a()
	h.Write([]byte(session))
	return Pods[int(h.Sum32())%3]
}

type AdVariant struct {
	Creative string
	Rendition
}

func AdLadder(p Pod) []AdVariant {
	var out []AdVariant
	for _, a := range p.Ads {
		for _, r := range Content {
			if adRungs[r.Name] {
				out = append(out, AdVariant{a.ID, r})
			}
		}
	}
	return out
}

func RungByName(n string) (Rendition, bool) {
	for _, r := range Content {
		if r.Name == n {
			return r, true
		}
	}
	return Rendition{}, false
}

func Allowed(device string) []Rendition {
	d, ok := Devices[device]
	if !ok {
		d = Devices["tv"]
	}
	var out []Rendition
	for _, r := range Content {
		if r.Height <= d.MaxHeight && r.Kbps <= d.MaxKbps {
			out = append(out, r)
		}
	}
	return out
}

type Seg struct {
	Seq      int
	Dur      float64
	URI      string
	Ad       bool
	Disc     bool
	CueOut   float64
	CueCont  string
	CueIn    bool
	Creative string
}

type Playlist struct {
	Target   int
	MediaSeq int
	DiscSeq  int
	Segs     []Seg
}

type Options struct {
	Session string
	Device  string
	At      float64
	Rung    string
	Pod     string
}

type Set struct {
	Master   string
	Media    Playlist
	Pod      Pod
	Ads      []AdVariant
	Rung     Rendition
	Variants []Variant
}

type Variant struct {
	Name   string
	Kbps   int
	Width  int
	Height int
	FPS    float64
	Codecs string
}

func StreamCodecs(r Rendition) string { return r.Codec + "," + audio }

func Master(session, device string, at float64, rs []Rendition) string {
	var b strings.Builder
	b.WriteString("#EXTM3U\n#EXT-X-VERSION:6\n")
	for _, r := range rs {
		fmt.Fprintf(&b, "#EXT-X-STREAM-INF:BANDWIDTH=%d,RESOLUTION=%dx%d,FRAME-RATE=%.3f,CODECS=\"%s\"\n/api/session/%s/%s.m3u8?device=%s&at=%.0f\n",
			r.Kbps*1000, r.Width, r.Height, r.FPS, StreamCodecs(r), session, r.Name, device, at)
	}
	return b.String()
}

type slot struct {
	dur      float64
	creative string
}

// slicePod fits the pod to the break: trims an overrun, pads a shortfall with slate.
func slicePod(p Pod) []slot {
	left := BreakSeconds
	var out []slot
	add := func(id string, d float64) {
		for d > 1e-9 && left > 1e-9 {
			s := AdSegSeconds
			if d < s {
				s = d
			}
			if left < s {
				s = left
			}
			out = append(out, slot{s, id})
			d -= s
			left -= s
		}
	}
	for _, a := range p.Ads {
		add(a.ID, a.Dur)
	}
	add("slate", left)
	return out
}

func cycleSegs(session string, c int, rung string, slots []slot) []Seg {
	per := ContentPerCyc + len(slots)
	seq := c * per
	segs := make([]Seg, 0, per)
	for i := 0; i < ContentPerCyc; i++ {
		s := Seg{Seq: seq, Dur: TargetDuration, URI: fmt.Sprintf("/seg/%s/%d.m4s", rung, seq)}
		if i == 0 && c > 0 {
			s.Disc, s.CueIn = true, true
		}
		segs = append(segs, s)
		seq++
	}
	for i, sl := range slots {
		s := Seg{Seq: seq, Dur: sl.dur, Ad: true, Creative: sl.creative, URI: fmt.Sprintf("/ad/%s/%s/%d.m4s", sl.creative, rung, seq)}
		if i == 0 {
			s.Disc, s.CueOut = true, BreakSeconds
		}
		segs = append(segs, s)
		seq++
	}
	return segs
}

func Build(o Options, cache *Cache) Set {
	rs := Allowed(o.Device)
	rung, ok := RungByName(o.Rung)
	if !ok || !contains(rs, rung.Name) {
		rung = rs[len(rs)-1]
		for _, r := range rs {
			if r.Name == "720p-2800" {
				rung = r
			}
		}
	}
	pod := PodFor(o.Session, o.Pod)
	slots := slicePod(pod)
	cur := int(o.At) / CycleSeconds
	var all []Seg
	var ends []float64
	disc0 := 0
	first := cur - 1
	if first < 0 {
		first = 0
	}
	if first > 0 {
		disc0 = 2*first - 1
	}
	for c := first; c <= cur; c++ {
		segs := cache.cycle(o.Session, pod.ID, rung.Name, c, slots)
		t := float64(c * CycleSeconds)
		for _, s := range segs {
			t += s.Dur
			all = append(all, s)
			ends = append(ends, t)
		}
	}
	n := 0
	for n < len(all) && ends[n] <= o.At {
		n++
	}
	lo := n - WindowSegments
	if lo < 0 {
		lo = 0
	}
	win := append([]Seg(nil), all[lo:n]...)
	for _, s := range all[:lo] {
		if s.Disc {
			disc0++
		}
	}
	if len(win) > 0 && win[0].Ad && win[0].CueOut == 0 {
		var el float64
		for i := lo - 1; i >= 0 && all[i].Ad; i-- {
			el += all[i].Dur
		}
		win[0].CueCont = fmt.Sprintf("%.3f/%.3f", el, BreakSeconds)
	}
	set := Set{Media: Playlist{Target: TargetDuration, DiscSeq: disc0, Segs: win}, Pod: pod, Ads: AdLadder(pod), Rung: rung}
	if len(win) > 0 {
		set.Media.MediaSeq = win[0].Seq
	}
	set.Master = Master(o.Session, o.Device, o.At, rs)
	set.Variants = ParseMaster(set.Master)
	return set
}

func contains(rs []Rendition, n string) bool {
	for _, r := range rs {
		if r.Name == n {
			return true
		}
	}
	return false
}
