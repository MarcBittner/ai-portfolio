package hls

import (
	"fmt"
	"strconv"
	"strings"
)

func Render(p Playlist) string {
	var b strings.Builder
	fmt.Fprintf(&b, "#EXTM3U\n#EXT-X-VERSION:6\n#EXT-X-TARGETDURATION:%d\n#EXT-X-MEDIA-SEQUENCE:%d\n#EXT-X-DISCONTINUITY-SEQUENCE:%d\n", p.Target, p.MediaSeq, p.DiscSeq)
	for _, s := range p.Segs {
		if s.CueIn {
			b.WriteString("#EXT-X-CUE-IN\n")
		}
		if s.Disc {
			b.WriteString("#EXT-X-DISCONTINUITY\n")
		}
		if s.CueOut > 0 {
			fmt.Fprintf(&b, "#EXT-X-CUE-OUT:%.3f\n#EXT-X-DATERANGE:ID=\"brk-%d\",CLASS=\"ssai-break\",DURATION=%.3f\n", s.CueOut, s.Seq, s.CueOut)
		}
		if s.CueCont != "" {
			fmt.Fprintf(&b, "#EXT-X-CUE-OUT-CONT:%s\n", s.CueCont)
		}
		fmt.Fprintf(&b, "#EXTINF:%.3f,\n%s\n", s.Dur, s.URI)
	}
	return b.String()
}

func Parse(text string) (Playlist, error) {
	p := Playlist{}
	var cur Seg
	seq := 0
	have := false
	for _, ln := range strings.Split(text, "\n") {
		ln = strings.TrimSpace(ln)
		switch {
		case ln == "":
		case strings.HasPrefix(ln, "#EXT-X-TARGETDURATION:"):
			p.Target, _ = strconv.Atoi(ln[22:])
		case strings.HasPrefix(ln, "#EXT-X-MEDIA-SEQUENCE:"):
			p.MediaSeq, _ = strconv.Atoi(ln[22:])
			seq = p.MediaSeq
		case strings.HasPrefix(ln, "#EXT-X-DISCONTINUITY-SEQUENCE:"):
			p.DiscSeq, _ = strconv.Atoi(ln[30:])
		case ln == "#EXT-X-DISCONTINUITY":
			cur.Disc = true
		case ln == "#EXT-X-CUE-IN":
			cur.CueIn = true
		case strings.HasPrefix(ln, "#EXT-X-CUE-OUT-CONT:"):
			cur.CueCont = ln[20:]
		case strings.HasPrefix(ln, "#EXT-X-CUE-OUT:"):
			cur.CueOut, _ = strconv.ParseFloat(ln[15:], 64)
		case strings.HasPrefix(ln, "#EXTINF:"):
			d := strings.TrimSuffix(ln[8:], ",")
			if i := strings.Index(d, ","); i >= 0 {
				d = d[:i]
			}
			cur.Dur, _ = strconv.ParseFloat(d, 64)
			have = true
		case strings.HasPrefix(ln, "#"):
		default:
			if !have {
				return p, fmt.Errorf("uri %q without EXTINF", ln)
			}
			cur.URI, cur.Seq = ln, seq
			if strings.HasPrefix(ln, "/ad/") {
				cur.Ad = true
				if parts := strings.Split(ln, "/"); len(parts) > 2 {
					cur.Creative = parts[2]
				}
			}
			p.Segs = append(p.Segs, cur)
			cur, have = Seg{}, false
			seq++
		}
	}
	if p.Target == 0 {
		return p, fmt.Errorf("missing EXT-X-TARGETDURATION")
	}
	return p, nil
}

func ParseMaster(text string) []Variant {
	var out []Variant
	lines := strings.Split(text, "\n")
	for i, ln := range lines {
		if !strings.HasPrefix(ln, "#EXT-X-STREAM-INF:") || i+1 >= len(lines) {
			continue
		}
		v := Variant{}
		attrs := splitAttrs(ln[18:])
		v.Kbps = atoi(attrs["BANDWIDTH"]) / 1000
		fmt.Sscanf(attrs["RESOLUTION"], "%dx%d", &v.Width, &v.Height)
		v.FPS, _ = strconv.ParseFloat(attrs["FRAME-RATE"], 64)
		v.Codecs = strings.Trim(attrs["CODECS"], `"`)
		u := lines[i+1]
		u = u[strings.LastIndex(u, "/")+1:]
		if q := strings.Index(u, ".m3u8"); q >= 0 {
			u = u[:q]
		}
		v.Name = u
		out = append(out, v)
	}
	return out
}

func splitAttrs(s string) map[string]string {
	m := map[string]string{}
	inq, start := false, 0
	emit := func(end int) {
		kv := s[start:end]
		if i := strings.Index(kv, "="); i > 0 {
			m[kv[:i]] = kv[i+1:]
		}
	}
	for i, ch := range s {
		if ch == '"' {
			inq = !inq
		} else if ch == ',' && !inq {
			emit(i)
			start = i + 1
		}
	}
	emit(len(s))
	return m
}

func atoi(s string) int { n, _ := strconv.Atoi(s); return n }
