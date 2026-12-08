package hls

import (
	"fmt"
	"math"
	"strings"
)

type Finding struct {
	ID       string `json:"id"`
	Severity string `json:"severity"`
	Title    string `json:"title"`
	Detail   string `json:"detail"`
}

var Rules = []Finding{
	{"SSAI-01", "error", "Missing discontinuity at an ad boundary", ""},
	{"SSAI-02", "error", "Segment longer than the target duration", ""},
	{"SSAI-03", "error", "Ad pod length differs from the cue-out length", ""},
	{"SSAI-04", "error", "Ad codec differs from the content codec", ""},
	{"SSAI-05", "error", "Ad frame rate differs from the content frame rate", ""},
	{"SSAI-06", "error", "Break not closed with a cue-in", ""},
	{"SSAI-07", "error", "Media sequence moved backwards between refreshes", ""},
	{"SSAI-08", "warn", "No ad variant at the content resolution", ""},
}

type Input struct {
	Variants []Variant
	Ads      []AdVariant
	Rung     string
	Cur      Playlist
	Prev     *Playlist
}

func rule(id, detail string) Finding {
	for _, r := range Rules {
		if r.ID == id {
			r.Detail = detail
			return r
		}
	}
	return Finding{ID: id, Detail: detail}
}

// Lint applies the rules in order; the HLS rounding rule (EXTINF rounded to an integer must not exceed TARGETDURATION) is why 6.4 passes and 6.6 does not.
func Lint(in Input) []Finding {
	var out []Finding
	p := in.Cur
	for i, s := range p.Segs {
		if int(math.Round(s.Dur)) > p.Target {
			out = append(out, rule("SSAI-02", fmt.Sprintf("segment %d lasts %.3f s, target is %d s", s.Seq, s.Dur, p.Target)))
		}
		if i > 0 && p.Segs[i-1].Ad != s.Ad && !s.Disc {
			out = append(out, rule("SSAI-01", fmt.Sprintf("segment %d switches between content and ad without EXT-X-DISCONTINUITY", s.Seq)))
		}
	}
	for i, s := range p.Segs {
		if s.CueOut > 0 {
			sum, closed := 0.0, false
			for j := i; j < len(p.Segs); j++ {
				if !p.Segs[j].Ad {
					closed = true
					break
				}
				sum += p.Segs[j].Dur
			}
			if closed && math.Abs(sum-s.CueOut) > 0.05 {
				out = append(out, rule("SSAI-03", fmt.Sprintf("cue-out says %.1f s, the ad segments add up to %.1f s", s.CueOut, sum)))
			}
		}
		if i > 0 && p.Segs[i-1].Ad && !s.Ad && !s.CueIn {
			out = append(out, rule("SSAI-06", fmt.Sprintf("content resumes at segment %d without EXT-X-CUE-IN", s.Seq)))
		}
	}
	if in.Prev != nil && len(p.Segs) > 0 && len(in.Prev.Segs) > 0 && p.MediaSeq < in.Prev.MediaSeq {
		out = append(out, rule("SSAI-07", fmt.Sprintf("media sequence went from %d to %d", in.Prev.MediaSeq, p.MediaSeq)))
	}
	var content *Variant
	for i := range in.Variants {
		if in.Variants[i].Name == in.Rung {
			content = &in.Variants[i]
		}
	}
	if content != nil && hasAd(p) {
		seenCodec, seenFPS, sameRes := map[string]bool{}, map[string]bool{}, false
		for _, a := range in.Ads {
			if a.Width != content.Width || a.Height != content.Height {
				continue
			}
			sameRes = true
			if codecOf(StreamCodecs(a.Rendition)) != codecOf(content.Codecs) && !seenCodec[a.Creative] {
				seenCodec[a.Creative] = true
				out = append(out, rule("SSAI-04", fmt.Sprintf("creative %s is %s, content is %s", a.Creative, codecOf(StreamCodecs(a.Rendition)), codecOf(content.Codecs))))
			}
			if math.Abs(a.FPS-content.FPS) > 0.01 && !seenFPS[a.Creative] {
				seenFPS[a.Creative] = true
				out = append(out, rule("SSAI-05", fmt.Sprintf("creative %s runs %.0f fps, content runs %.0f fps", a.Creative, a.FPS, content.FPS)))
			}
		}
		if !sameRes {
			out = append(out, rule("SSAI-08", fmt.Sprintf("no ad variant at %dx%d; the player will rescale the ad", content.Width, content.Height)))
		}
	}
	return out
}

func hasAd(p Playlist) bool {
	for _, s := range p.Segs {
		if s.Ad {
			return true
		}
	}
	return false
}

func codecOf(codecs string) string { return strings.Split(codecs, ",")[0] }
