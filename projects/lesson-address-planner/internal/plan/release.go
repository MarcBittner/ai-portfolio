package plan

import (
	"encoding/xml"
	"fmt"
	"io"
	"maps"
	"sort"

	"lessonaddress/internal/pages"
)

// Map is the plan as a list of addresses, for the templates and for the release check.
func (p *Plan) Map() []pages.Page {
	var out []pages.Page
	for i, t := range p.Today {
		if p.Of[i] >= 0 {
			to := p.Target[i]
			out = append(out, pages.Page{URL: t.URL, Lang: t.Lang, Canonical: to.Canonical, Hreflang: to.Hreflang, Sitemap: to.Sitemap})
		}
	}
	return out
}

// Compare holds a crawl against an address map and names each difference.
func Compare(want, crawl []pages.Page) []string {
	at := map[string]*pages.Page{}
	for i := range crawl {
		at[crawl[i].URL] = &crawl[i]
	}
	var out []string
	say := func(u, format string, a ...any) { out = append(out, u+": "+fmt.Sprintf(format, a...)) }
	for _, w := range want {
		g, ok := at[w.URL]
		switch main := w.Canonical == w.URL; {
		case !ok:
			say(w.URL, "is missing from the crawl")
		case g.Status != 200:
			say(w.URL, "answers %d", g.Status)
		case g.Blocked:
			say(w.URL, "is blocked by robots.txt")
		case g.Noindex:
			say(w.URL, "says noindex")
		case g.Canonical != w.Canonical && !(main && g.Canonical == ""):
			say(w.URL, "canonical is %q, not %q", g.Canonical, w.Canonical)
		case !maps.Equal(g.Hreflang, w.Hreflang):
			say(w.URL, "hreflang is %q, not %q", pages.Alternates(g.Hreflang), pages.Alternates(w.Hreflang))
		case main && g.Shell():
			say(w.URL, "has no lesson text without JavaScript")
		case g.Sitemap != w.Sitemap:
			say(w.URL, "in the sitemap: %v, not %v", g.Sitemap, w.Sitemap)
		}
	}
	return out
}

type link struct {
	Rel  string `xml:"rel,attr"`
	Lang string `xml:"hreflang,attr"`
	Href string `xml:"href,attr"`
}
type entry struct {
	Loc  string `xml:"loc"`
	Alts []link `xml:"xhtml:link"`
}

// WriteSitemap lists the addresses to be found, each with its versions in other languages.
func WriteSitemap(out io.Writer, list []pages.Page) error {
	doc := struct {
		XMLName xml.Name `xml:"urlset"`
		NS      string   `xml:"xmlns,attr"`
		XHTML   string   `xml:"xmlns:xhtml,attr"`
		URL     []entry  `xml:"url"`
	}{NS: "http://www.sitemaps.org/schemas/sitemap/0.9", XHTML: "http://www.w3.org/1999/xhtml"}
	for _, p := range list {
		if !p.Sitemap {
			continue
		}
		e := entry{Loc: p.URL}
		langs := make([]string, 0, len(p.Hreflang))
		for l := range p.Hreflang {
			langs = append(langs, l)
		}
		sort.Strings(langs)
		for _, l := range langs {
			e.Alts = append(e.Alts, link{"alternate", l, p.Hreflang[l]})
		}
		doc.URL = append(doc.URL, e)
	}
	if _, err := io.WriteString(out, xml.Header); err != nil {
		return err
	}
	enc := xml.NewEncoder(out)
	enc.Indent("", "  ")
	return enc.Encode(doc)
}

// Find gives the place of an address in the crawl, or -1.
func (p *Plan) Find(address string) int {
	if i, ok := p.byURL[address]; ok {
		return i
	}
	return -1
}
