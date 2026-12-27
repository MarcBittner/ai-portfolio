// Package pages holds what a crawl knows about an address, and reads it from HTML or CSV.
package pages

import (
	"encoding/csv"
	"errors"
	"fmt"
	"io"
	"net/url"
	"sort"
	"strconv"
	"strings"
)

// Page is one address as a crawler finds it.
type Page struct {
	URL       string            `json:"url"`
	Status    int               `json:"status"`
	Lang      string            `json:"lang"`
	Content   string            `json:"content"`
	Canonical string            `json:"canonical"`
	Noindex   bool              `json:"noindex"`
	Blocked   bool              `json:"blocked"`
	Hreflang  map[string]string `json:"hreflang"`
	Sitemap   bool              `json:"sitemap"`
	// Text is what the server sends. Rendered is what stands there once scripts have run.
	Text     string `json:"-"`
	Rendered string `json:"-"`
	Links    int    `json:"links"`
	Searches int    `json:"searches"`
	Title    string `json:"title"`
}

// Body is the text a learner reads.
func (p *Page) Body() string {
	if len(p.Rendered) > len(p.Text) {
		return p.Rendered
	}
	return p.Text
}

// Shell says that the lesson text is missing until scripts run.
func (p *Page) Shell() bool { return len(p.Text)*2 < len(p.Rendered) }

// MaxRows keeps one upload from filling the memory of the server.
const MaxRows = 20000

var columns = map[string]bool{"url": true, "lang": true, "text": true, "status": true, "content_id": true, "canonical": true, "robots": true,
	"blocked": true, "hreflang": true, "sitemap": true, "rendered_text": true, "links": true, "searches": true, "title": true}

func yes(s string) (bool, bool) {
	switch strings.ToLower(s) {
	case "yes", "true", "1":
		return true, true
	case "", "no", "false", "0":
		return false, true
	}
	return false, false
}

// Clean makes addresses comparable. It leaves the path as it is, because servers may tell letter case apart.
func Clean(raw string) (string, error) {
	u, err := url.Parse(strings.TrimSpace(raw))
	if err != nil || (u.Scheme != "http" && u.Scheme != "https") || u.Host == "" {
		return "", fmt.Errorf("%q is not a full http or https address", raw)
	}
	u.Host, u.Fragment = strings.ToLower(u.Host), ""
	if u.Path == "" {
		u.Path = "/"
	}
	return u.String(), nil
}

// ReadCSV reads a crawl export. Errors name the line.
func ReadCSV(in io.Reader) ([]Page, error) { return read(in, "url", "lang", "text") }

// ReadMap reads an address map, as WriteMap writes it.
func ReadMap(in io.Reader) ([]Page, error) {
	return read(in, "url", "lang", "canonical", "hreflang", "sitemap")
}

func read(in io.Reader, needs ...string) ([]Page, error) {
	r := csv.NewReader(in)
	r.FieldsPerRecord = -1
	r.TrimLeadingSpace = true
	head, err := r.Read()
	if errors.Is(err, io.EOF) {
		return nil, errors.New("the file is empty")
	} else if err != nil {
		return nil, fmt.Errorf("this is not a CSV file: %w", err)
	}
	at := map[string]int{}
	for i, h := range head {
		h = strings.ToLower(strings.TrimSpace(strings.TrimPrefix(h, "\ufeff")))
		if columns[h] {
			at[h] = i
		}
	}
	for _, need := range needs {
		if _, ok := at[need]; !ok {
			return nil, fmt.Errorf("the first line has no column %q. It needs %s", need, strings.Join(needs, ", "))
		}
	}
	var out []Page
	seen := map[string]int{}
	for {
		row, err := r.Read()
		if errors.Is(err, io.EOF) {
			break
		} else if err != nil {
			return nil, fmt.Errorf("this is not a CSV file: %w", err)
		}
		line, _ := r.FieldPos(0)
		if len(out) == MaxRows {
			return nil, fmt.Errorf("more than %d addresses. Send one section of the site at a time", MaxRows)
		}
		get := func(name string) string {
			if i, ok := at[name]; ok && i < len(row) {
				return strings.TrimSpace(row[i])
			}
			return ""
		}
		bad := func(format string, a ...any) error {
			return fmt.Errorf("line %d: %s", line, fmt.Sprintf(format, a...))
		}
		p := Page{Status: 200, Lang: get("lang"), Content: get("content_id"), Text: get("text"), Rendered: get("rendered_text"), Title: get("title")}
		if p.URL, err = Clean(get("url")); err != nil {
			return nil, bad("%v", err)
		}
		if first, ok := seen[p.URL]; ok {
			return nil, bad("%s is already on line %d", p.URL, first)
		}
		seen[p.URL] = line
		if p.Lang == "" {
			return nil, bad("lang is empty")
		}
		if c := get("canonical"); c != "" {
			if p.Canonical, err = Clean(c); err != nil {
				return nil, bad("canonical %v", err)
			}
		}
		for name, to := range map[string]*int{"status": &p.Status, "links": &p.Links, "searches": &p.Searches} {
			if s := get(name); s != "" {
				if *to, err = strconv.Atoi(s); err != nil || *to < 0 || *to > 1e9 {
					return nil, bad("%s is %q, which is not a whole number", name, s)
				}
			}
		}
		for name, to := range map[string]*bool{"blocked": &p.Blocked, "sitemap": &p.Sitemap} {
			v, ok := yes(get(name))
			if !ok {
				return nil, bad("%s is %q. Write yes or no", name, get(name))
			}
			*to = v
		}
		p.Noindex = Noindex(get("robots"))
		if p.Hreflang, err = readAlternates(get("hreflang")); err != nil {
			return nil, bad("%v", err)
		}
		out = append(out, p)
	}
	if len(out) == 0 {
		return nil, errors.New("there is no address below the first line")
	}
	return out, nil
}

// Noindex reads a robots meta tag or header.
func Noindex(robots string) bool {
	for _, part := range strings.FieldsFunc(strings.ToLower(robots), func(r rune) bool { return r == ',' || r == ' ' || r == ':' }) {
		if part == "noindex" || part == "none" {
			return true
		}
	}
	return false
}

func readAlternates(s string) (map[string]string, error) {
	out := map[string]string{}
	for _, part := range strings.Fields(s) {
		tag, to, ok := strings.Cut(part, "=")
		if !ok {
			return nil, fmt.Errorf("hreflang %q. Write it as es=https://… pt=https://…", part)
		}
		u, err := Clean(to)
		if err != nil {
			return nil, fmt.Errorf("hreflang %w", err)
		}
		out[strings.ToLower(tag)] = u
	}
	return out, nil
}

// Alternates writes hreflang the way ReadCSV reads it.
func Alternates(m map[string]string) string {
	var out []string
	for tag, u := range m {
		out = append(out, tag+"="+u)
	}
	sort.Strings(out)
	return strings.Join(out, " ")
}

func word(b bool) string {
	if b {
		return "yes"
	}
	return "no"
}

// WriteMap writes what each address should say.
func WriteMap(out io.Writer, list []Page) error {
	w := csv.NewWriter(out)
	_ = w.Write([]string{"url", "lang", "canonical", "hreflang", "sitemap"})
	for _, p := range list {
		_ = w.Write([]string{p.URL, p.Lang, p.Canonical, Alternates(p.Hreflang), word(p.Sitemap)})
	}
	w.Flush()
	return w.Error()
}

// WriteCSV writes a crawl the way ReadCSV reads it.
func WriteCSV(out io.Writer, list []Page) error {
	w := csv.NewWriter(out)
	_ = w.Write([]string{"url", "lang", "content_id", "title", "canonical", "robots", "blocked", "hreflang", "sitemap", "searches", "links", "text", "rendered_text"})
	for _, p := range list {
		robots := ""
		if p.Noindex {
			robots = "noindex"
		}
		_ = w.Write([]string{p.URL, p.Lang, p.Content, p.Title, p.Canonical, robots, word(p.Blocked), Alternates(p.Hreflang), word(p.Sitemap),
			strconv.Itoa(p.Searches), strconv.Itoa(p.Links), p.Text, p.Rendered})
	}
	w.Flush()
	return w.Error()
}
