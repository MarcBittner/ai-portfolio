package stream

import (
	"strings"
	"testing"
	"time"
)

func TestGoodNetworkStaysNearLiveAt720p(t *testing.T) {
	segs := Simulate(nil, 60)
	s := Summarize(segs)
	if s.LostSec != 0 || s.WorstDelay > 5 {
		t.Fatalf("lost %v delay %v", s.LostSec, s.WorstDelay)
	}
	if last := segs[len(segs)-1]; last.Rung != 0 {
		t.Fatalf("rung %d", last.Rung)
	}
}

func TestAdaptiveLosesLessThanFixedOnRoughStretch(t *testing.T) {
	a := Summarize(Simulate(RoughStretch(false), 90))
	f := Summarize(Simulate(RoughStretch(true), 90))
	if a.LostSec >= f.LostSec {
		t.Fatalf("adaptive %v fixed %v", a.LostSec, f.LostSec)
	}
}

func TestLostSignalDropsOldSegmentsAndRecovers(t *testing.T) {
	segs := Simulate([]Change{{At: 10, Network: "lost"}, {At: 50, Network: "good"}}, 90)
	s := Summarize(segs)
	if s.LostSec < 20 {
		t.Fatalf("lost %v", s.LostSec)
	}
	if last := segs[len(segs)-1]; last.Lost || last.Delay() > 6 {
		t.Fatalf("did not recover: %+v", last)
	}
}

func TestSettledSegmentsNeverChange(t *testing.T) {
	c := RoughStretch(false)
	early, late := Simulate(c, 40), Simulate(c, 80)
	for i, g := range early {
		if late[i] != g {
			t.Fatalf("segment %d changed: %+v %+v", i, g, late[i])
		}
	}
}

func TestPlaylistWindowAndVOD(t *testing.T) {
	segs := Simulate([]Change{{At: 20, Network: "lost"}, {At: 40, Network: "good"}}, 60)
	live := Playlist(segs, time.Unix(0, 0), false)
	if n := strings.Count(live, "#EXTINF"); n != window {
		t.Fatalf("window %d", n)
	}
	vod := Playlist(segs, time.Unix(0, 0), true)
	if !strings.Contains(vod, "#EXT-X-ENDLIST") || !strings.Contains(vod, "#EXT-X-DISCONTINUITY\n") {
		t.Fatal(vod)
	}
}

func TestClipWaitsThenCutsOneQuality(t *testing.T) {
	c := []Change{{At: 14, Network: "weak"}}
	if _, _, ready := ClipPlan(Simulate(c, 20), 20); ready {
		t.Fatal("ready too early")
	}
	files, _, ready := ClipPlan(Simulate(c, 60), 20)
	if !ready || len(files) == 0 {
		t.Fatal("no clip")
	}
	for _, f := range files {
		if f[:4] != files[0][:4] {
			t.Fatalf("mixed quality %v", files)
		}
	}
}
