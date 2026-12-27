// Package sample is an invented learning site. It serves its pages as HTML, and Crawl reads them back over HTTP.
package sample

import (
	_ "embed"
	"encoding/json"
	"encoding/xml"
	"fmt"
	"html/template"
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"sort"
	"strings"

	"lessonaddress/internal/pages"
)

const Host = "https://learn.example"

//go:embed lessons.json
var source []byte

type text struct {
	title    string
	searches int
	body     string
}

func (t *text) UnmarshalJSON(b []byte) error {
	return json.Unmarshal(b, &[]any{&t.title, &t.searches, &t.body})
}

var languages = []string{"en", "es", "pt", "fr", "de"}

func path(l, course, id string) string {
	if l == "en" {
		return "/" + course + "/" + id
	}
	return "/" + l + "/" + course + "/" + id
}

// Today is the site with the habits of its templates, before any ticket.
func Today() []pages.Page {
	var lessons []struct {
		ID      string
		Courses []string
		Text    map[string]text
		Adapted map[string]text
	}
	if err := json.Unmarshal(source, &lessons); err != nil {
		panic(err)
	}
	german := map[string]int{"add-fractions": 9900, "photosynthesis": 90500, "slope": 8100, "water-cycle": 49500, "pythagorean-theorem": 110000, "supply-and-demand": 27100, "cell-division": 5400}
	var out []pages.Page
	for _, x := range lessons {
		first := map[string]string{}
		for _, l := range languages {
			first[l] = Host + path(l, x.Courses[0], x.ID)
		}
		add := func(l, course string, t text, translated bool) {
			p := pages.Page{URL: Host + path(l, course, x.ID), Status: 200, Lang: l, Content: x.ID, Title: t.title, Text: t.body, Rendered: t.body,
				Searches: t.searches, Hreflang: map[string]string{}, Sitemap: course != "print"}
			// Each course has its own template, and each was built by somebody else.
			p.Canonical = p.URL
			switch {
			case course == "print":
				p.Canonical, p.Blocked = "", true
			case course == "practice":
				p.Canonical, p.Text = "", ""
			case strings.HasPrefix(course, "grade-") && l == "es":
				p.Canonical = first["en"]
			case strings.HasPrefix(course, "grade-") && l == "fr":
				p.Noindex = true
			case l == "es" && x.ID == "supply-and-demand":
				p.Canonical = first["en"]
			case course == "earth-science" && l == "pt":
				p.Noindex = true
			}
			if course == x.Courses[0] && course != "practice" {
				for _, o := range languages {
					p.Hreflang[o] = first[o]
				}
			}
			if !translated {
				p.Searches = german[x.ID]
			}
			out = append(out, p)
		}
		for _, l := range languages {
			t, translated := x.Text[l]
			if !translated {
				if l != "de" {
					continue
				}
				t = x.Text["en"]
			}
			for _, course := range x.Courses {
				if l == "de" && (course == "practice" || course == "print") {
					continue
				}
				add(l, course, t, translated)
			}
		}
		for course, t := range x.Adapted {
			add("en", course, t, true)
		}
	}
	return out
}

var page = template.Must(template.New("").Parse(`<!doctype html>
<html lang="{{.Lang}}">
<head>
<meta charset="utf-8">
<title>{{.Title}}</title>
{{if .Noindex}}<meta name="robots" content="noindex">
{{end}}{{if .Canonical}}<link rel="canonical" href="{{.Canonical}}">
{{end}}{{range $l, $u := .Hreflang}}<link rel="alternate" hreflang="{{$l}}" href="{{$u}}">
{{end}}</head>
<body>
<nav>{{range .Nav}}<a href="{{.}}">{{.}}</a> {{end}}</nav>
<main data-content-id="{{.Content}}">{{if .Text}}<h1>{{.Title}}</h1><p>{{.Text}}</p>{{else}}<div id="app"></div>{{end}}</main>
{{if not .Text}}<script id="lesson" type="application/json">{{.Script}}</script>
<script>document.getElementById("app").textContent = JSON.parse(document.getElementById("lesson").textContent).text</script>
{{end}}</body>
</html>
`))

func pathOf(address string) string {
	u, err := url.Parse(address)
	if err != nil {
		return "/"
	}
	return u.Path
}

// Site serves the pages in the state given.
func Site(now []pages.Page) http.Handler {
	mux := http.NewServeMux()
	at := make(map[string]*pages.Page, len(now))
	nav := map[string][]string{}
	for i := range now {
		p := pathOf(now[i].URL)
		at[p] = &now[i]
		// A page links to the lessons of its own course and language.
		folder := p[:strings.LastIndex(p, "/")]
		nav[folder] = append(nav[folder], p)
	}
	folders := make([]string, 0, len(nav))
	for f := range nav {
		folders = append(folders, f)
	}
	sort.Strings(folders)
	mux.HandleFunc("GET /robots.txt", func(w http.ResponseWriter, _ *http.Request) {
		fmt.Fprint(w, "User-agent: *\n")
		for i := range now {
			if now[i].Blocked {
				fmt.Fprintf(w, "Disallow: %s$\n", pathOf(now[i].URL))
			}
		}
		fmt.Fprintf(w, "Sitemap: %s/sitemap.xml\n", Host)
	})
	mux.HandleFunc("GET /sitemap.xml", func(w http.ResponseWriter, _ *http.Request) {
		var urls []string
		for i := range now {
			if now[i].Sitemap {
				urls = append(urls, now[i].URL)
			}
		}
		w.Header().Set("Content-Type", "application/xml")
		_ = xml.NewEncoder(w).Encode(struct {
			XMLName xml.Name `xml:"http://www.sitemaps.org/schemas/sitemap/0.9 urlset"`
			URL     []string `xml:"url>loc"`
		}{URL: urls})
	})
	mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		fmt.Fprint(w, "<!doctype html><html lang=en><title>Home</title>")
		for _, f := range folders {
			fmt.Fprintf(w, "<a href=%q>%s</a> ", nav[f][0], f)
		}
	})
	mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
		p, ok := at[r.URL.Path]
		if !ok {
			http.NotFound(w, r)
			return
		}
		folder := r.URL.Path[:strings.LastIndex(r.URL.Path, "/")]
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		_ = page.Execute(w, struct {
			*pages.Page
			Nav    []string
			Script any
		}{p, nav[folder], map[string]string{"text": p.Rendered}})
	})
	return mux
}

// Crawl walks the site from its front page and reads robots.txt, the sitemap and each page.
// Search numbers do not stand in the HTML, so they come from `searches`.
func Crawl(site http.Handler, searches map[string]int) ([]pages.Page, error) {
	get := func(address string) *http.Response {
		w := httptest.NewRecorder()
		site.ServeHTTP(w, httptest.NewRequest(http.MethodGet, address, nil))
		return w.Result()
	}
	robots, _ := io.ReadAll(get(Host + "/robots.txt").Body)
	rules := pages.ReadRobots(string(robots))
	var listed struct {
		URL []string `xml:"url>loc"`
	}
	if err := xml.NewDecoder(get(Host + "/sitemap.xml").Body).Decode(&listed); err != nil {
		return nil, fmt.Errorf("sitemap.xml: %w", err)
	}
	inSitemap := map[string]bool{}
	for _, u := range listed.URL {
		inSitemap[u] = true
	}
	var out []pages.Page
	links := map[string]int{}
	seen := map[string]bool{Host + "/": true}
	queue := append([]string{Host + "/"}, listed.URL...)
	for _, u := range listed.URL {
		seen[u] = true
	}
	for len(queue) > 0 {
		u := queue[0]
		queue = queue[1:]
		res := get(u)
		p, to, err := pages.ReadHTML(u, res.StatusCode, res.Header, res.Body)
		if err != nil {
			return nil, err
		}
		for _, l := range to {
			if l != u {
				links[l]++
			}
			if !seen[l] && strings.HasPrefix(l, Host+"/") {
				seen[l] = true
				queue = append(queue, l)
			}
		}
		if u == Host+"/" {
			continue
		}
		p.Blocked, p.Sitemap, p.Searches = rules.Blocks(pathOf(u)), inSitemap[u], searches[u]
		out = append(out, p)
	}
	for i := range out {
		out[i].Links = links[out[i].URL]
	}
	sort.Slice(out, func(a, b int) bool { return out[a].URL < out[b].URL })
	return out, nil
}

// Recrawl serves a state of the site and reads it back.
func Recrawl(now []pages.Page) ([]pages.Page, error) {
	searches := map[string]int{}
	for i := range now {
		searches[now[i].URL] = now[i].Searches
	}
	return Crawl(Site(now), searches)
}

// HTML is one page as the site serves it.
func HTML(now []pages.Page, address string) string {
	w := httptest.NewRecorder()
	Site(now).ServeHTTP(w, httptest.NewRequest(http.MethodGet, address, nil))
	return w.Body.String()
}
