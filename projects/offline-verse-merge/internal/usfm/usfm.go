// Package usfm reads and writes the part of USFM that matters for merging:
// chapters, verses (with bridges such as 8-9) and the layout between them.
package usfm

import (
	"fmt"
	"regexp"
	"strconv"
	"strings"
	"unicode/utf8"
)

// Verse is the smallest piece that is ever merged. It covers more than one
// verse number when the translators joined verses.
type Verse struct {
	From, To int
	Ref      string   // as written after \v: "8", "8-9"
	Lead     []string // headings and paragraph marks standing in front of it
	Body     string
}

type Chapter struct {
	Number int
	Verses []Verse
	Tail   []string // what stands after the last verse
}

type Book struct {
	Header   []string
	Chapters []Chapter
}

// ParseError points at the line a person has to fix.
type ParseError struct {
	Line int
	Msg  string
}

func (e *ParseError) Error() string {
	if e.Line == 0 {
		return e.Msg
	}
	return fmt.Sprintf("line %d: %s", e.Line, e.Msg)
}

const maxVerse = 200

var (
	anyMarker = regexp.MustCompile(`\\\+?[A-Za-z]+[0-9]*(?:-[se])?\*?`)
	marker    = regexp.MustCompile(`\\([a-z]+[0-9]*)([*-]?)`)
	structure = regexp.MustCompile(`^(?:id|ide|usfm|sts|rem|h[0-9]?|toca?[0-9]|imt[a-z0-9]*|is[0-9]?|ip[a-z]?|io[a-z0-9]*|ili[0-9]?|ie|mte?[0-9]?|c|v|cl|cp|cd|p|m|po|pr|cls|pmo|pm|pmc|pmr|pi[0-9]?|mi|nb|pc|ph[0-9]?|lit|q[0-9]?|qr|qc|qa|qm[0-9]?|qd|b|li[0-9]?|lh|lf|lim[0-9]?|tr|ms[0-9]?|mr|s[0-9]?|sr|r|d|sp|sd[0-9]?)$`)
	glued     = regexp.MustCompile(`^[vc][0-9]+$`)
	heading   = regexp.MustCompile(`^\\(ms[0-9]?|mr|s[0-9]?|sr|r|d|sp|sd[0-9]?|cl|cp|cd)( |$)`)
	verseRef  = regexp.MustCompile(`^([0-9]{1,3})([a-z])?(?:-([0-9]{1,3})([a-z])?)?$`)
	direction = strings.NewReplacer("\u200e", "", "\u200f", "")
)

type piece struct {
	marker, text string
	line         int
}

func (p piece) String() string {
	return strings.TrimRight(`\`+p.marker+" "+p.text, " ")
}

func split(src string) ([]piece, *ParseError) {
	var out []piece
	var marks [][]int
	line, at := 1, 0
	for _, m := range marker.FindAllStringSubmatchIndex(src, -1) {
		name := src[m[2]:m[3]]
		line += strings.Count(src[at:m[0]], "\n")
		at = m[0]
		if glued.MatchString(name) {
			return nil, &ParseError{line, fmt.Sprintf(`"\%s" needs a space before the number`, name)}
		}
		if m[4] == m[5] && structure.MatchString(name) {
			marks = append(marks, m)
			out = append(out, piece{marker: name, line: line})
		}
	}
	first := len(src)
	if len(marks) > 0 {
		first = marks[0][0]
	}
	if strings.TrimSpace(src[:first]) != "" {
		return nil, &ParseError{Line: 1, Msg: `text stands before the first marker; a USFM file starts with \id`}
	}
	for i, m := range marks {
		end := len(src)
		if i+1 < len(marks) {
			end = marks[i+1][0]
		}
		out[i].text = strings.Join(strings.Fields(src[m[3]:end]), " ")
	}
	return out, nil
}

type span struct {
	from, to  int
	head, end string // part letters: 8a-9b has a and b
}

func parseRef(s string) (span, bool) {
	m := verseRef.FindStringSubmatch(s)
	if m == nil {
		return span{}, false
	}
	from, _ := strconv.Atoi(m[1])
	to := from
	if m[3] != "" {
		to, _ = strconv.Atoi(m[3])
	}
	end := m[4]
	if m[3] == "" {
		end = m[2]
	}
	return span{from, to, m[2], end}, from >= 1 && to >= from && to <= maxVerse
}

// Parse reads one book. White space is normalised, words and markers are kept.
func Parse(src string) (Book, error) {
	if !utf8.ValidString(src) {
		return Book{}, &ParseError{Msg: "the file is not UTF-8 text"}
	}
	src = strings.ReplaceAll(strings.TrimPrefix(src, "\ufeff"), "\r", "")
	if strings.TrimSpace(src) == "" {
		return Book{}, &ParseError{Msg: "the file is empty"}
	}
	pieces, perr := split(src)
	if perr != nil {
		return Book{}, perr
	}
	var b Book
	var pending, body []string // body holds the lines of the verse being read
	lastPart := ""
	seen := map[int]bool{}
	verses := 0
	closeVerse := func() {
		if n := len(b.Chapters); n > 0 && len(b.Chapters[n-1].Verses) > 0 && len(body) > 0 {
			vs := b.Chapters[n-1].Verses
			vs[len(vs)-1].Body = strings.Join(body, "\n")
		}
		body = nil
	}
	closeChapter := func() {
		closeVerse()
		if n := len(b.Chapters); n > 0 {
			b.Chapters[n-1].Tail = pending
			pending = nil
		}
	}
	for _, p := range pieces {
		fail := func(format string, a ...any) (Book, error) {
			return Book{}, &ParseError{p.line, fmt.Sprintf(format, a...)}
		}
		switch {
		case p.marker == "c":
			num, rest, _ := strings.Cut(p.text, " ")
			n, err := strconv.Atoi(num)
			if err != nil || n < 1 || n > 200 {
				return fail(`\c needs a chapter number, found "%s"`, num)
			}
			if seen[n] {
				return fail("chapter %d appears twice", n)
			}
			if k := len(b.Chapters); k > 0 && b.Chapters[k-1].Number > n {
				return fail("chapter %d comes after chapter %d", n, b.Chapters[k-1].Number)
			}
			seen[n] = true
			closeChapter()
			b.Chapters = append(b.Chapters, Chapter{Number: n})
			if rest != "" {
				pending = append(pending, rest)
			}
		case len(b.Chapters) == 0 && p.marker == "v":
			return fail(`verse %s stands before the first \c`, p.text)
		case len(b.Chapters) == 0:
			b.Header = append(b.Header, p.String())
		case p.marker == "v":
			ch := &b.Chapters[len(b.Chapters)-1]
			ref, words, _ := strings.Cut(p.text, " ")
			ref = direction.Replace(ref)
			sp, ok := parseRef(ref)
			if !ok {
				return fail(`"\v %s" is not a verse number`, ref)
			}
			verses++
			if n := len(ch.Verses); n > 0 {
				last := &ch.Verses[n-1]
				if sp.from <= last.To {
					// 4a and 4b are two parts of one verse, so they travel together.
					if sp.from == last.To && lastPart != "" && sp.head > lastPart {
						body = append(append(body, pending...), strings.TrimRight(`\v `+ref+" "+words, " "))
						last.To, lastPart = sp.to, sp.end
						pending = nil
						continue
					}
					if sp.from == last.To {
						return fail("verse %d:%d appears twice", ch.Number, sp.from)
					}
					return fail("verse %d:%s comes after %d:%s", ch.Number, ref, ch.Number, last.Ref)
				}
			}
			closeVerse()
			ch.Verses = append(ch.Verses, Verse{From: sp.from, To: sp.to, Ref: ref, Lead: pending})
			pending, body, lastPart = nil, []string{words}, sp.end
		default:
			ch := &b.Chapters[len(b.Chapters)-1]
			s := p.String()
			if len(ch.Verses) == 0 || p.text == "" || heading.MatchString(s) {
				pending = append(pending, s)
				continue
			}
			// Words after a paragraph mark still belong to the verse before it.
			body = append(append(body, pending...), s)
			pending = nil
		}
	}
	closeChapter()
	if len(b.Chapters) == 0 {
		return Book{}, &ParseError{Msg: `no chapter found; the file needs \c and \v markers`}
	}
	if verses == 0 {
		return Book{}, &ParseError{Msg: `no verse found; the file needs \v markers`}
	}
	return b, nil
}

func (v Verse) String() string {
	return strings.Join(append(append([]string{}, v.Lead...), strings.TrimRight(`\v `+v.Ref+" "+v.Body, " ")), "\n")
}

// Blank reports a verse number with no words behind it.
func (v Verse) Blank() bool {
	return strings.TrimSpace(anyMarker.ReplaceAllString(v.Body, "")) == ""
}

func (b Book) String() string {
	lines := append([]string{}, b.Header...)
	for _, c := range b.Chapters {
		lines = append(lines, fmt.Sprintf(`\c %d`, c.Number))
		for _, v := range c.Verses {
			lines = append(lines, v.String())
		}
		lines = append(lines, c.Tail...)
	}
	return strings.Join(lines, "\n") + "\n"
}

// Chapter returns the chapter with that number, or nil.
func (b *Book) Chapter(n int) *Chapter {
	for i := range b.Chapters {
		if b.Chapters[i].Number == n {
			return &b.Chapters[i]
		}
	}
	return nil
}

// Clone copies the chapter and verse lists, so that edits stay local.
func (b Book) Clone() Book {
	out := Book{Header: append([]string{}, b.Header...)}
	for _, c := range b.Chapters {
		c.Verses = append([]Verse{}, c.Verses...)
		c.Tail = append([]string{}, c.Tail...)
		out.Chapters = append(out.Chapters, c)
	}
	return out
}

// Fragment reads the verses of one chapter from a piece of USFM.
func Fragment(chapter int, text string) ([]Verse, error) {
	if strings.TrimSpace(text) == "" {
		return nil, &ParseError{Msg: "the text is empty"}
	}
	b, err := Parse(fmt.Sprintf("\\c %d\n%s", chapter, text))
	if err != nil {
		if pe, ok := err.(*ParseError); ok && pe.Line > 1 {
			pe.Line--
		}
		return nil, err
	}
	if len(b.Chapters) != 1 {
		return nil, &ParseError{Msg: "the text runs into another chapter"}
	}
	if len(b.Chapters[0].Tail) > 0 {
		return nil, &ParseError{Msg: "a heading or paragraph mark stands after the last verse"}
	}
	return b.Chapters[0].Verses, nil
}
