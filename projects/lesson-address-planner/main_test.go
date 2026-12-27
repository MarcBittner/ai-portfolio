package main

import (
	"bytes"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"lessonaddress/internal/pages"
	"lessonaddress/internal/plan"
	"lessonaddress/internal/sample"
)

func TestReleaseCheck(t *testing.T) {
	dir := t.TempDir()
	today, err := sample.Recrawl(sample.Today())
	if err != nil {
		t.Fatal(err)
	}
	p := plan.New(today, plan.Settings{Share: 0.6, Default: "en"})
	write := func(name string, how func(*bytes.Buffer) error) string {
		var b bytes.Buffer
		if err := how(&b); err != nil {
			t.Fatal(err)
		}
		path := filepath.Join(dir, name)
		if err := os.WriteFile(path, b.Bytes(), 0o600); err != nil {
			t.Fatal(err)
		}
		return path
	}
	want := write("map", func(b *bytes.Buffer) error { return pages.WriteMap(b, p.Map()) })
	good := write("good", func(b *bytes.Buffer) error { return pages.WriteCSV(b, p.Apply(plan.Names...)) })
	broken := write("broken", func(b *bytes.Buffer) error { return pages.WriteCSV(b, p.DropLanguage(p.Apply(plan.Names...))) })
	for _, c := range []struct {
		args []string
		code int
		say  string
	}{
		{[]string{"check", want, good}, 0, "All 73 addresses"},
		{[]string{"check", want, broken}, 1, "Stop the release"},
		{[]string{"check", want, filepath.Join(dir, "none")}, 2, "no such file"},
		{[]string{"check"}, 2, "usage"},
	} {
		var out bytes.Buffer
		code := command(c.args, &out, &out)
		if code != c.code || !strings.Contains(out.String(), c.say) {
			t.Errorf("%v: %d %s", c.args, code, out.String())
		}
	}
}
