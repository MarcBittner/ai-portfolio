package hls

import (
	"strings"
	"sync"
	"testing"
)

func opt(s string, at float64) Options {
	return Options{Session: s, Device: "tv", At: at, Rung: "720p-2800", Pod: "pod-a"}
}

func lintSet(set Set, prev *Playlist) []Finding {
	return Lint(Input{Variants: set.Variants, Ads: set.Ads, Rung: set.Rung.Name, Cur: set.Media, Prev: prev})
}

func ids(fs []Finding) string {
	var o []string
	for _, f := range fs {
		o = append(o, f.ID)
	}
	return strings.Join(o, ",")
}

func TestRoundTrip(t *testing.T) {
	set := Build(opt("s1", 3606), nil)
	got, err := Parse(Render(set.Media))
	if err != nil || len(got.Segs) != len(set.Media.Segs) || got.MediaSeq != set.Media.MediaSeq || got.DiscSeq != set.Media.DiscSeq {
		t.Fatalf("round trip: %v %+v", err, got)
	}
	for i := range got.Segs {
		if got.Segs[i].URI != set.Media.Segs[i].URI || got.Segs[i].Ad != set.Media.Segs[i].Ad {
			t.Fatalf("seg %d differs", i)
		}
	}
}

func TestBreakAdds30AndCleanLint(t *testing.T) {
	for _, pod := range []string{"pod-a", "pod-b", "pod-c", "pod-d"} {
		for _, at := range []float64{3606, 3606, 3640, 3700, 90, 130} {
			o := opt("s1", at)
			o.Pod = pod
			set := Build(o, nil)
			if f := lintSet(set, nil); len(f) != 0 {
				t.Errorf("%s at %.0f: clean build has findings %s\n%s", pod, at, ids(f), Render(set.Media))
			}
		}
	}
	set := Build(opt("s1", 3606), nil)
	sum := 0.0
	for _, s := range set.Media.Segs {
		if s.Ad {
			sum += s.Dur
		}
	}
	if sum != 30 {
		t.Fatalf("ad seconds in window at 3606 = %v", sum)
	}
}

func TestDiscSeqMonotonic(t *testing.T) {
	prev := -1
	for at := 60.0; at < 1000; at += 6 {
		s := Build(opt("s1", at), nil)
		if s.Media.DiscSeq < prev {
			t.Fatalf("disc seq went back at %.0f", at)
		}
		prev = s.Media.DiscSeq
	}
}

func TestEveryDefectCaught(t *testing.T) {
	for _, d := range Defects {
		set := Build(opt("s1", 3606), nil)
		mut, prev := Inject(d.Kind, set)
		got := ids(lintSet(mut, prev))
		if d.Rule == "" {
			if got != "" {
				t.Errorf("%s: benign near-miss flagged %s", d.Kind, got)
			}
			continue
		}
		if !strings.Contains(got, d.Rule) {
			t.Errorf("%s: want %s, got %q", d.Kind, d.Rule, got)
		}
	}
}

func TestDeviceCaps(t *testing.T) {
	for _, r := range Allowed("mobile") {
		if r.Height > 720 || r.Kbps > 3000 {
			t.Fatalf("mobile got %s", r.Name)
		}
	}
	if len(ParseMaster(Build(Options{Session: "x", Device: "mobile", At: 600}, nil).Master)) != len(Allowed("mobile")) {
		t.Fatal("master variants")
	}
}

func TestCacheSameOutputUnderRace(t *testing.T) {
	c := NewCache()
	want := Render(Build(opt("s9", 3606), nil).Media)
	var wg sync.WaitGroup
	for i := 0; i < 32; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if got := Render(Build(opt("s9", 3606), c).Media); got != want {
				t.Error("cached build differs")
			}
		}()
	}
	wg.Wait()
}
