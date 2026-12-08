package hls

// Defects are the injectable faults, one per lint rule plus the benign near-miss.
var Defects = []struct{ Kind, Rule, Title string }{
	{"no-discontinuity", "SSAI-01", "Drop the discontinuity at the ad boundary"},
	{"long-segment", "SSAI-02", "Make a segment 6.6 s in a 6 s playlist"},
	{"pod-overrun", "SSAI-03", "Let the ad pod run 1 s past the cue-out"},
	{"codec-mismatch", "SSAI-04", "Serve an HEVC creative into an H.264 stream"},
	{"fps-mismatch", "SSAI-05", "Serve a 25 fps creative into a 30 fps stream"},
	{"no-cue-in", "SSAI-06", "Drop the cue-in after the break"},
	{"seq-regress", "SSAI-07", "Restart the media sequence on a refresh"},
	{"no-ad-variant", "SSAI-08", "Remove the ad variant at the content resolution"},
	{"near-miss", "", "Benign: a 6.4 s segment (rounds to 6, legal)"},
}

func firstAd(p *Playlist) int {
	for i, s := range p.Segs {
		if s.Ad && s.Disc {
			return i
		}
	}
	for i, s := range p.Segs {
		if s.Ad {
			return i
		}
	}
	return -1
}

func firstResume(p *Playlist) int {
	for i := 1; i < len(p.Segs); i++ {
		if p.Segs[i-1].Ad && !p.Segs[i].Ad {
			return i
		}
	}
	return -1
}

// Inject mutates a copy of the set and returns it with the previous refresh when the defect needs one.
func Inject(kind string, set Set) (Set, *Playlist) {
	set.Media.Segs = append([]Seg(nil), set.Media.Segs...)
	set.Ads = append([]AdVariant(nil), set.Ads...)
	p := &set.Media
	var prev *Playlist
	switch kind {
	case "no-discontinuity":
		if i := firstAd(p); i >= 0 {
			p.Segs[i].Disc = false
		}
	case "long-segment":
		if len(p.Segs) > 0 {
			p.Segs[0].Dur = 6.6
		}
	case "pod-overrun":
		if i := firstAd(p); i >= 0 {
			for j := i; j < len(p.Segs) && p.Segs[j].Ad; j++ {
				if j+1 >= len(p.Segs) || !p.Segs[j+1].Ad {
					p.Segs[j].Dur += 1
				}
			}
		}
	case "codec-mismatch":
		for i := range set.Ads {
			if set.Ads[i].Creative == set.Pod.Ads[0].ID {
				set.Ads[i].Codec = "hvc1.1.6.L120.90"
			}
		}
	case "fps-mismatch":
		for i := range set.Ads {
			if set.Ads[i].Creative == set.Pod.Ads[0].ID {
				set.Ads[i].FPS = 25
			}
		}
	case "no-cue-in":
		if i := firstResume(p); i >= 0 {
			p.Segs[i].CueIn = false
		}
	case "seq-regress":
		cp := *p
		cp.Segs = append([]Seg(nil), p.Segs...)
		prev = &cp
		p.MediaSeq = 0
	case "no-ad-variant":
		keep := set.Ads[:0:0]
		for _, a := range set.Ads {
			if a.Name != set.Rung.Name {
				keep = append(keep, a)
			}
		}
		for i := range keep {
			if keep[i].Width == set.Rung.Width && keep[i].Height == set.Rung.Height {
				keep[i].Width, keep[i].Height = 1, 1
			}
		}
		set.Ads = keep
	case "near-miss":
		if len(p.Segs) > 0 {
			p.Segs[0].Dur = 6.4
		}
	}
	return set, prev
}
