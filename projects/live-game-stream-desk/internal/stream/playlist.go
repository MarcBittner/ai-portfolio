package stream

import (
	"fmt"
	"strings"
	"time"
)

const window = 6

func published(segs []Segment) []Segment {
	out := make([]Segment, 0, len(segs))
	for _, g := range segs {
		if !g.Lost {
			out = append(out, g)
		}
	}
	return out
}

func breaks(prev, cur Segment) bool {
	return cur.Index != prev.Index+1 || cur.Rung != prev.Rung || cur.Index%LoopLength == 0
}

// Playlist writes an HLS media playlist: a sliding live window, or the whole game once it has ended.
func Playlist(segs []Segment, start time.Time, ended bool) string {
	pub := published(segs)
	first := 0
	if !ended && len(pub) > window {
		first = len(pub) - window
	}
	gone := 0
	for i := 1; i <= first && i < len(pub); i++ {
		if breaks(pub[i-1], pub[i]) {
			gone++
		}
	}
	var b strings.Builder
	fmt.Fprintf(&b, "#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:2\n#EXT-X-MEDIA-SEQUENCE:%d\n#EXT-X-DISCONTINUITY-SEQUENCE:%d\n", first, gone)
	if ended {
		b.WriteString("#EXT-X-PLAYLIST-TYPE:VOD\n")
	}
	for i := first; i < len(pub); i++ {
		g := pub[i]
		if i > 0 && breaks(pub[i-1], g) {
			b.WriteString("#EXT-X-DISCONTINUITY\n")
		}
		when := start.Add(time.Duration(float64(g.Index) * SegmentSec * float64(time.Second)))
		fmt.Fprintf(&b, "#EXT-X-PROGRAM-DATE-TIME:%s\n#EXTINF:2.000,\n/media/%s/seg%03d.ts\n", when.UTC().Format("2006-01-02T15:04:05.000Z"), Ladder[g.Rung].Name, g.Index%LoopLength)
	}
	if ended {
		b.WriteString("#EXT-X-ENDLIST\n")
	}
	return b.String()
}

// ClipPlan picks the segments from 8 s before a play to 2 s after it. All are cut at the lowest
// quality in the window so they can be joined without re-encoding. ready is false until the
// phone has sent or given up on the whole window.
func ClipPlan(segs []Segment, play float64) (files []string, missingSec float64, ready bool) {
	from, to := int(max(play-8, 0)/SegmentSec), int((play+2)/SegmentSec)
	if to >= len(segs) {
		return nil, 0, false
	}
	rung := 0
	for _, g := range segs[from : to+1] {
		if !g.Lost {
			rung = max(rung, g.Rung)
		}
	}
	for _, g := range segs[from : to+1] {
		if g.Lost {
			missingSec += SegmentSec
			continue
		}
		files = append(files, fmt.Sprintf("%s/seg%03d.ts", Ladder[rung].Name, g.Index%LoopLength))
	}
	return files, missingSec, true
}
