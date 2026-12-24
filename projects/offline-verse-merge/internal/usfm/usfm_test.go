package usfm

import (
	"strings"
	"testing"
)

const small = `\id RUT draft
\h Ruth
\c 1
\s Leaving home
\p
\v 1 One \f + \fr 1.1 \ft a note\f* here.
\v 2-3 Two
and three.
\q1 A poem line
\q2 and its end.
\s The road
\p
\v 4a First half.
\p
\v 4b Second half.
\b
\c 2
\p
\v 1 Next.
`

func parse(t *testing.T, s string) Book {
	t.Helper()
	b, err := Parse(s)
	if err != nil {
		t.Fatal(err)
	}
	return b
}

func TestVersesKeepBridgesPoetryNotesAndLayout(t *testing.T) {
	b := parse(t, small)
	v := b.Chapters[0].Verses
	if len(v) != 3 {
		t.Fatalf("verses: %+v", v)
	}
	if strings.Join(v[0].Lead, "|") != `\s Leaving home|\p` || !strings.Contains(v[0].Body, `\ft a note\f*`) {
		t.Errorf("verse 1: %+v", v[0])
	}
	if v[1].From != 2 || v[1].To != 3 || v[1].Body != "Two and three.\n\\q1 A poem line\n\\q2 and its end." {
		t.Errorf("bridge: %+v", v[1])
	}
	if v[2].From != 4 || v[2].To != 4 || !strings.Contains(v[2].Body, `\v 4b Second half.`) {
		t.Errorf("parts 4a and 4b are one verse: %+v", v[2])
	}
	if strings.Join(b.Chapters[0].Tail, "") != `\b` {
		t.Errorf("tail: %v", b.Chapters[0].Tail)
	}
}

func TestWritingAndReadingAgainChangesNothing(t *testing.T) {
	b := parse(t, small)
	once := b.String()
	if twice := parse(t, once).String(); twice != once {
		t.Errorf("not stable:\n%s\n---\n%s", once, twice)
	}
	if strings.Join(strings.Fields(once), " ") != strings.Join(strings.Fields(small), " ") {
		t.Errorf("words were lost:\n%s", once)
	}
}

func TestWindowsFilesAndVersesOnOneLine(t *testing.T) {
	b := parse(t, "\ufeff\\id X\r\n\\c 1\r\n\\p\\v 1 One. \\v 2 Two.\r\n")
	if n := len(b.Chapters[0].Verses); n != 2 {
		t.Fatalf("want 2 verses, got %d", n)
	}
}

func TestErrorsNameTheLine(t *testing.T) {
	for in, want := range map[string]string{
		"":                                      "empty",
		"hello":                                 "before the first marker",
		"\\id X\n\\p text":                      "no chapter",
		"\\id X\n\\c 1\n\\p":                    "no verse",
		"\\id X\n\\v 1 a":                       "line 2: verse 1",
		"\\c 1\n\\v 1 a\n\\v 1 b":               "line 3: verse 1:1 appears twice",
		"\\c 1\n\\v 1-3 a\n\\v 2 b":             "line 3: verse 1:2 comes after 1:1-3",
		"\\c 1\n\\v 1 a\n\\v 2-3 b\n\\v 3 c":    "line 4: verse 1:3 appears twice",
		"\\c 1\n\\v 1 a\n\\v2 b":                "line 3: \"\\v2\" needs a space",
		"\\c 1\n\\v x a":                        "not a verse number",
		"\\c 1\n\\v 9-8 a":                      "not a verse number",
		"\\c one\n\\v 1 a":                      "needs a chapter number",
		"\\c 1\n\\v 1 a\n\\c 1\n\\v 1 b":        "line 3: chapter 1 appears twice",
		"\\c 1\n\\v 1a a\n\\v 1a b":             "line 3: verse 1:1 appears twice",
		"\\c 1\n\\v 1 \xff\xfe":                 "not UTF-8",
		"\\c 1\n\\v 1-99999999999999999999 a\n": "not a verse number",
	} {
		_, err := Parse(in)
		if err == nil || !strings.Contains(err.Error(), want) {
			t.Errorf("%q: want %q, got %v", in, want, err)
		}
	}
}

func TestBlank(t *testing.T) {
	b := parse(t, "\\c 1\n\\v 1\n\\v 2 \\f + \\f*\n\\v 3 a\n")
	got := []bool{}
	for _, v := range b.Chapters[0].Verses {
		got = append(got, v.Blank())
	}
	// A note without words still has its caller sign, so it is not blank.
	if !got[0] || got[1] || got[2] {
		t.Errorf("blank: %v", got)
	}
}

func FuzzParse(f *testing.F) {
	f.Add(small)
	f.Add("\\c 1\n\\v 1a x\n\\s h\n\\v 1b-2 y\n\\q z\n\\c 2 \\v 3")
	f.Fuzz(func(t *testing.T, in string) {
		b, err := Parse(in)
		if err != nil {
			return
		}
		again, err := Parse(b.String())
		if err != nil {
			t.Fatalf("cannot read its own output: %v\n%s", err, b.String())
		}
		if again.String() != b.String() {
			t.Fatalf("not stable:\n%q\n%q", b.String(), again.String())
		}
	})
}
