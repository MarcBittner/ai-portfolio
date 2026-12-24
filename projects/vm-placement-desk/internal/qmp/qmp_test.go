package qmp

import (
	"bufio"
	"io"
	"strings"
	"testing"
	"time"
)

func fakeMonitor(t *testing.T, answers ...string) (io.Reader, io.Writer) {
	t.Helper()
	outR, outW := io.Pipe()
	inR, inW := io.Pipe()
	go func() {
		io.WriteString(outW, `{"QMP":{"version":{}}}`+"\n")
		s := bufio.NewScanner(inR)
		for i := 0; s.Scan() && i < len(answers); i++ {
			io.WriteString(outW, answers[i]+"\n")
		}
		outW.Close()
	}()
	return outR, inW
}

func TestExecute(t *testing.T) {
	r, w := fakeMonitor(t, `{"return":{}}`,
		`{"event":"STOP"}`+"\n"+`{"return":{"status":"running"}}`,
		`{"error":{"class":"GenericError","desc":"no migration"}}`)
	var seen []Line
	c, err := New(r, w, func(l Line) { seen = append(seen, l) }, time.Second)
	if err != nil {
		t.Fatal(err)
	}
	got, err := c.Execute("query-status", nil)
	if err != nil || !strings.Contains(string(got), "running") {
		t.Fatalf("%s %v", got, err)
	}
	if _, err := c.Execute("migrate_cancel", nil); err == nil || !strings.Contains(err.Error(), "no migration") {
		t.Fatalf("error reply lost: %v", err)
	}
	if _, err := c.Execute("query-status", nil); err == nil {
		t.Fatal("closed monitor not reported")
	}
}
