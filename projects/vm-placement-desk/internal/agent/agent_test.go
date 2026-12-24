package agent

import (
	"strings"
	"testing"

	"vmplacementdesk/internal/qmp"
)

func TestParseWord(t *testing.T) {
	n, err := ParseWord("0000000000008000: 0x0000002a\r\n")
	if err != nil || n != 42 {
		t.Fatal(n, err)
	}
	if _, err := ParseWord("unknown command"); err == nil {
		t.Fatal("bad answer accepted")
	}
}

func TestParseProgress(t *testing.T) {
	p, err := ParseProgress([]byte(`{"status":"active","total-time":9,"ram":{"transferred":10,"remaining":3,"dirty-sync-count":2,"mbps":1.5}}`))
	if err != nil || p.Status != "active" || p.Transferred != 10 || p.Passes != 2 {
		t.Fatal(p, err)
	}
}

func TestArgsDestinationWaits(t *testing.T) {
	if strings.Contains(strings.Join(Args("a", ""), " "), "-incoming") {
		t.Fatal("source must not wait")
	}
	if !strings.Contains(strings.Join(Args("a", "unix:/x"), " "), "-incoming defer") {
		t.Fatal("destination must wait")
	}
}

func TestCompact(t *testing.T) {
	var lines []qmp.Line
	for i := 0; i < 10; i++ {
		lines = append(lines, qmp.Line{Dir: ">", JSON: `{"execute":"query-migrate"}`}, qmp.Line{Dir: "<", JSON: `{}`})
	}
	got := Compact(lines)
	if len(got) != 9 || got[4].JSON != "6 more polls" {
		t.Fatal(got)
	}
}
