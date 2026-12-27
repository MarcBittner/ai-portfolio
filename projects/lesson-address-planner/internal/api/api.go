// Package api answers the page. It keeps nothing between two requests: the browser sends all it needs.
package api

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"slices"
	"sort"
	"strings"

	"lessonaddress/internal/lang"
	"lessonaddress/internal/pages"
	"lessonaddress/internal/plan"
	"lessonaddress/internal/sample"
)

const maxBody = 8 << 20

type Ask struct {
	CSV     string         `json:"csv"`
	Share   float64        `json:"share"`
	Default string         `json:"default"`
	Main    []string       `json:"main"`
	Days    map[string]int `json:"days"`
	Shipped []string       `json:"shipped"`
	Broken  bool           `json:"broken"`
	Lesson  string         `json:"lesson"`
	Kind    string         `json:"kind"`
}

type Lesson struct {
	Key       string `json:"key"`
	Title     string `json:"title"`
	Addresses int    `json:"addresses"`
	Languages int    `json:"languages"`
	Searches  int    `json:"searches"`
	Risk      int    `json:"risk"`
	Bad       int    `json:"bad"`
	Untidy    int    `json:"untidy"`
}

type Cell struct {
	URL   string     `json:"url"`
	Row   string     `json:"row"`
	Lang  string     `json:"lang"`
	Role  string     `json:"role"`
	Look  string     `json:"look"`
	Say   string     `json:"say"`
	Why   string     `json:"why"`
	Notes []string   `json:"notes"`
	Own   float64    `json:"own"`
	Now   pages.Page `json:"now"`
	To    plan.Tags  `json:"to"`
	Main  string     `json:"main"`
	Words [2]int     `json:"words"`
	Head  string     `json:"head"`
}

type Missing struct {
	Lang     string `json:"lang"`
	Lessons  int    `json:"lessons"`
	Searches int    `json:"searches"`
}

type Reply struct {
	Pages    int         `json:"pages"`
	Lessons  []Lesson    `json:"lessons"`
	More     int         `json:"more"`
	Versions int         `json:"versions"`
	Searches int         `json:"searches"`
	Today    plan.Totals `json:"today"`
	Now      plan.Totals `json:"now"`
	Order    plan.Order  `json:"order"`
	Stopped  []string    `json:"stopped"`
	Differ   int         `json:"differ"`
	Open     string      `json:"open"`
	Langs    []string    `json:"langs"`
	Rows     []string    `json:"rows"`
	Cells    []Cell      `json:"cells"`
	Missing  []Missing   `json:"missing"`
}

type badAsk struct{ error }

func bad(format string, a ...any) error { return badAsk{fmt.Errorf(format, a...)} }

type state struct {
	plan   *plan.Plan
	now    []pages.Page
	sample bool
}

func (a *Ask) work() (*state, error) {
	if !(a.Share >= 0 && a.Share <= 1) {
		return nil, bad("the translated share must be from 0 to 100%%")
	}
	if strings.TrimSpace(a.Default) == "" {
		return nil, bad("choose a default language")
	}
	for name, d := range a.Days {
		if d < 0 || d > 365 {
			return nil, bad("days for %q must be from 0 to 365", name)
		}
	}
	for _, name := range a.Shipped {
		if !slices.Contains(plan.Names, name) {
			return nil, bad("there is no ticket %q", name)
		}
	}
	s := &state{sample: a.CSV == ""}
	var today []pages.Page
	var err error
	if s.sample {
		today, err = sample.Recrawl(sample.Today())
	} else if today, err = pages.ReadCSV(strings.NewReader(a.CSV)); err != nil {
		err = badAsk{err}
	}
	if err != nil {
		return nil, err
	}
	picked := map[string]bool{}
	for _, u := range a.Main {
		picked[u] = true
	}
	s.plan = plan.New(today, plan.Settings{Share: a.Share, Default: a.Default, Main: picked})
	s.now = s.plan.Apply(a.Shipped...)
	if a.Broken {
		s.now = s.plan.DropLanguage(s.now)
	}
	if s.sample {
		// Not the state we meant to serve, but the one that a crawler reads from the HTML.
		s.now, err = sample.Recrawl(s.now)
	}
	return s, err
}

// row is the path without its language, so that the versions of one page share a line.
func row(p *pages.Page) string {
	u, err := url.Parse(p.URL)
	if err != nil {
		return p.URL
	}
	parts := strings.Split(strings.Trim(u.Path, "/"), "/")
	if len(parts) > 1 && lang.Primary(parts[0]) == lang.Primary(p.Lang) {
		parts = parts[1:]
	}
	out := "/" + strings.Join(parts, "/")
	if u.RawQuery != "" {
		out += "?" + u.RawQuery
	}
	return out
}

const shown = 200

func (a *Ask) reply() (*Reply, error) {
	s, err := a.work()
	if err != nil {
		return nil, err
	}
	p := s.plan
	before, health := p.Check(p.Today), p.Check(s.now)
	r := &Reply{Pages: len(p.Today), Versions: len(p.Versions), Today: p.Total(before), Now: p.Total(health), Order: p.Best(a.Days), Stopped: []string{}, Missing: []Missing{}}

	byLesson := map[int]*Lesson{}
	langs := map[int]map[string]bool{}
	first := map[int]int{}
	for v, x := range p.Versions {
		l := byLesson[x.Lesson]
		if l == nil {
			l = &Lesson{}
			byLesson[x.Lesson], langs[x.Lesson], first[x.Lesson] = l, map[string]bool{}, v
		}
		// The lesson is named by its version in the default language, or else by its first one.
		if f := p.Versions[first[x.Lesson]]; l.Key == "" || x.Main && x.Lang == strings.ToLower(a.Default) && !(f.Main && f.Lang == x.Lang) {
			first[x.Lesson] = v
			w := p.Today[x.Winner]
			l.Key, l.Title = w.URL, w.Title
			if l.Title == "" {
				l.Title = row(&w)
			}
		}
		l.Addresses += len(x.Members)
		langs[x.Lesson][x.Lang] = true
		l.Languages = len(langs[x.Lesson])
		l.Searches += x.Searches
		r.Searches += x.Searches
		if health[v].Risk() {
			l.Bad++
			l.Risk += x.Searches
		} else if !health[v].Fine() {
			l.Untidy++
		}
	}
	for id, l := range byLesson {
		r.Lessons = append(r.Lessons, *l)
		if a.Lesson == l.Key {
			r.Open = l.Key
			r.cells(s, health, id)
		}
	}
	sort.Slice(r.Lessons, func(i, j int) bool {
		x, y := r.Lessons[i], r.Lessons[j]
		if x.Searches != y.Searches {
			return x.Searches > y.Searches
		}
		return x.Key < y.Key
	})
	if r.Open == "" && len(r.Lessons) > 0 {
		r.Open = r.Lessons[0].Key
		for id, l := range byLesson {
			if l.Key == r.Open {
				r.cells(s, health, id)
			}
		}
	}
	if len(r.Lessons) > shown {
		r.More = len(r.Lessons) - shown
		r.Lessons = r.Lessons[:shown]
	}
	r.missing(p)
	if len(a.Shipped) > 0 {
		differ := p.Differ(a.Shipped, s.now)
		r.Differ = len(differ)
		for _, i := range differ[:min(3, len(differ))] {
			r.Stopped = append(r.Stopped, fmt.Sprintf("%s: canonical is %s, planned is %s", path(s.now[i].URL), path(s.now[i].Canonical), path(p.Target[i].Canonical)))
		}
	}
	return r, nil
}

func path(address string) string {
	if address == "" {
		return "empty"
	}
	if u, err := url.Parse(address); err == nil {
		return u.RequestURI()
	}
	return address
}

func (r *Reply) missing(p *plan.Plan) {
	type key struct {
		lesson int
		lang   string
	}
	most := map[key]int{}
	for i, t := range p.Today {
		if p.Untranslated[i] {
			k := key{p.Versions[p.Of[i]].Lesson, strings.ToLower(t.Lang)}
			most[k] = max(most[k], t.Searches)
		}
	}
	for v := range p.Versions {
		delete(most, key{p.Versions[v].Lesson, p.Versions[v].Lang})
	}
	by := map[string]*Missing{}
	for k, n := range most {
		if by[k.lang] == nil {
			by[k.lang] = &Missing{Lang: k.lang}
		}
		by[k.lang].Lessons++
		by[k.lang].Searches += n
	}
	for _, m := range by {
		r.Missing = append(r.Missing, *m)
	}
	sort.Slice(r.Missing, func(i, j int) bool {
		x, y := r.Missing[i], r.Missing[j]
		return x.Searches > y.Searches || x.Searches == y.Searches && x.Lang < y.Lang
	})
}

func (r *Reply) cells(s *state, health []plan.Health, lesson int) {
	p := s.plan
	rows, langs := map[string]bool{}, map[string]bool{}
	for v, x := range p.Versions {
		if x.Lesson != lesson {
			continue
		}
		h := health[v]
		for _, i := range x.Members {
			if len(r.Cells) >= 300 {
				break
			}
			now := s.now[i]
			c := Cell{URL: now.URL, Row: row(&now), Lang: strings.ToLower(now.Lang), Own: p.Own[i], Now: now, To: p.Target[i], Main: p.Today[x.Winner].URL, Notes: h.Notes,
				Words: [2]int{len(lang.Words(now.Text)), len(lang.Words(now.Body()))}}
			switch {
			case i == x.Winner:
				c.Role, c.Why = "main", x.Why
			case p.Untranslated[i]:
				c.Role = "untranslated"
			default:
				c.Role = "copy"
			}
			if !x.Main && i == x.Winner {
				c.Role = "own"
			}
			c.Look, c.Say = look(p, h, v, i, &now)
			if s.sample {
				head, _, _ := strings.Cut(sample.HTML(s.now, now.URL), "</head>")
				c.Head = strings.TrimSpace(head[strings.Index(head, "<title>"):])
			}
			rows[c.Row], langs[c.Lang] = true, true
			r.Cells = append(r.Cells, c)
		}
	}
	for x := range rows {
		r.Rows = append(r.Rows, x)
	}
	for x := range langs {
		r.Langs = append(r.Langs, x)
	}
	// The first line is the one that holds the main address.
	lead := map[string]int{}
	for _, c := range r.Cells {
		if c.Role == "main" {
			lead[c.Row]++
			lead[c.Lang]++
		}
	}
	for _, list := range [][]string{r.Rows, r.Langs} {
		sort.Slice(list, func(i, j int) bool {
			if lead[list[i]] != lead[list[j]] {
				return lead[list[i]] > lead[list[j]]
			}
			return list[i] < list[j]
		})
	}
}

// look says in one or two words what an address does for its lesson at this moment.
func look(p *plan.Plan, h plan.Health, v, i int, now *pages.Page) (string, string) {
	bad := "rest"
	if h.Lost {
		bad = "bad"
	}
	switch {
	case i == h.Found && h.Empty:
		return "bad", "empty without scripts"
	case i == h.Found && !h.Fine():
		return "loose", "found, loose ends"
	case i == h.Found:
		return "good", "found"
	case now.Blocked:
		return bad, "blocked"
	case now.Noindex:
		return bad, "noindex"
	case now.Canonical == "" || now.Canonical == now.URL:
		return "bad", "competes"
	}
	to := p.Find(now.Canonical)
	switch {
	case to < 0 || p.Of[to] < 0:
		return "bad", "points nowhere"
	case to == h.Found:
		return "rest", "points to main"
	case p.Of[to] == v:
		return bad, "points to a copy"
	case p.Versions[p.Of[to]].Lesson == p.Versions[v].Lesson:
		return "bad", "points to " + p.Versions[p.Of[to]].Lang
	}
	return "bad", "points elsewhere"
}

func handle(slots chan struct{}, f func(a *Ask, w http.ResponseWriter) error) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "no-store")
		fail := func(status int, say string) {
			w.Header().Set("Content-Type", "application/json")
			w.WriteHeader(status)
			_ = json.NewEncoder(w).Encode(map[string]string{"error": say})
		}
		a := Ask{Share: 0.6, Default: "en"}
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, maxBody)).Decode(&a); err != nil {
			var big *http.MaxBytesError
			if errors.As(err, &big) {
				fail(http.StatusRequestEntityTooLarge, "More than 8 MB. Send one section of the site at a time.")
			} else {
				fail(http.StatusBadRequest, "The request is not valid JSON.")
			}
			return
		}
		select {
		case slots <- struct{}{}:
			defer func() { <-slots }()
		case <-r.Context().Done():
			return
		}
		if err := f(&a, w); err != nil {
			var b badAsk
			if errors.As(err, &b) {
				say := b.Error()
				fail(http.StatusUnprocessableEntity, strings.ToUpper(say[:1])+say[1:]+".")
			} else {
				fail(http.StatusInternalServerError, "The plan failed. Press Reset sample data and try again.")
			}
		}
	}
}

// Handler serves the API and the page from `web`.
func Handler(web string) http.Handler {
	mux := http.NewServeMux()
	// Two big crawls at once are what the memory of the container allows.
	slots := make(chan struct{}, 2)
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		fmt.Fprint(w, `{"status":"ok"}`)
	})
	mux.HandleFunc("POST /api/plan", handle(slots, func(a *Ask, w http.ResponseWriter) error {
		r, err := a.reply()
		if err != nil {
			return err
		}
		w.Header().Set("Content-Type", "application/json")
		return json.NewEncoder(w).Encode(r)
	}))
	mux.HandleFunc("POST /api/export", handle(slots, func(a *Ask, w http.ResponseWriter) error {
		var out bytes.Buffer
		var err error
		switch a.Kind {
		case "crawl":
			var today []pages.Page
			if today, err = sample.Recrawl(sample.Today()); err == nil {
				err = pages.WriteCSV(&out, today)
			}
		case "map", "sitemap":
			var s *state
			if s, err = a.work(); err != nil {
				return err
			}
			if a.Kind == "map" {
				err = pages.WriteMap(&out, s.plan.Map())
			} else {
				err = plan.WriteSitemap(&out, s.plan.Map())
			}
		default:
			return bad("there is no export %q", a.Kind)
		}
		if err != nil {
			return err
		}
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		_, err = w.Write(out.Bytes())
		return err
	}))
	files := http.FileServer(http.Dir(web))
	mux.HandleFunc("GET /", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Cache-Control", "no-cache")
		file, err := os.Stat(filepath.Join(web, filepath.Clean(r.URL.Path)))
		switch asset := strings.HasPrefix(r.URL.Path, "/assets/"); {
		case asset && (err != nil || file.IsDir()):
			http.NotFound(w, r)
			return
		case asset:
			w.Header().Set("Cache-Control", "public, max-age=31536000, immutable")
		case err != nil:
			// A mistyped address leads to the planner.
			http.Redirect(w, r, "/", http.StatusFound)
			return
		}
		files.ServeHTTP(w, r)
	})
	return mux
}
