package advisor

import "fmt"

const (
	PageBytes      = 4096
	KVKeyBytes     = 12
	KVOverhead     = 16
	SegmentHeader  = 32
	SnapshotBytes  = 24
	CacheLineBytes = 64
)

type CapInput struct {
	Members       int64
	EventsPerYear int64
	Years         int64
	AvgFrameBytes int64
}

func DefaultCap(avgFrame int64) CapInput {
	return CapInput{Members: 5_000_000, EventsPerYear: 48, Years: 5, AvgFrameBytes: avgFrame}
}

type Layout struct {
	Name         string
	Idea         string
	BytesPerYear int64
	TotalBytes   int64
	ReadPages    int64
	ReadLines    int64
	Recommended  bool
}

func ceilDiv(a, b int64) int64 { return (a + b - 1) / b }

// Project sizes three key-value layouts for the same event stream. Constants
// are the ones above; nothing here is measured from a real engine.
func Project(in CapInput) []Layout {
	ev := in.EventsPerYear
	total := ev * in.Years
	a := in.AvgFrameBytes + KVKeyBytes + KVOverhead
	la := Layout{Name: "A: one key per event", Idea: "key = member + event id, value = the entry",
		BytesPerYear: in.Members * ev * a, TotalBytes: in.Members * total * a,
		ReadPages: ceilDiv(total*a, PageBytes) + 1, ReadLines: ceilDiv(total*a, CacheLineBytes)}
	lb := Layout{Name: "B: one segment per member", Idea: "entries appended to the member's own segment, replay reads the whole segment",
		BytesPerYear: in.Members * ev * in.AvgFrameBytes,
		TotalBytes:   in.Members * (SegmentHeader + total*in.AvgFrameBytes),
		ReadPages:    ceilDiv(SegmentHeader+total*in.AvgFrameBytes, PageBytes),
		ReadLines:    ceilDiv(SegmentHeader+total*in.AvgFrameBytes, CacheLineBytes)}
	lc := Layout{Name: "C: segment plus hot snapshot", Idea: "B, plus a 24-byte balance and tier record per member; points expire after 365 days, so replay starts a year back",
		BytesPerYear: in.Members * (ev*in.AvgFrameBytes + SnapshotBytes),
		TotalBytes:   lb.TotalBytes + in.Members*SnapshotBytes,
		ReadPages:    1, ReadLines: 1, Recommended: true}
	return []Layout{la, lb, lc}
}

func (l Layout) Summary() string {
	return fmt.Sprintf("%s: %d MiB total, %d pages per full replay", l.Name, l.TotalBytes>>20, l.ReadPages)
}

// CapFacts is the text the model is asked to turn into advice.
func CapFacts(in CapInput) string {
	ls := Project(in)
	return fmt.Sprintf("%d members, %d events per member per year, %d years. "+
		"Layout A (one key per event) needs %d MiB and a balance read touches %d pages. "+
		"Layout B (one segment per member) needs %d MiB and a read touches %d pages. "+
		"Layout C (segment plus a %d-byte snapshot) needs %d MiB and a balance read touches %d page. "+
		"The rules recommend layout C because reads are cheapest.",
		in.Members, in.EventsPerYear, in.Years,
		ls[0].TotalBytes>>20, ls[0].ReadPages, ls[1].TotalBytes>>20, ls[1].ReadPages, SnapshotBytes, ls[2].TotalBytes>>20, ls[2].ReadPages)
}
