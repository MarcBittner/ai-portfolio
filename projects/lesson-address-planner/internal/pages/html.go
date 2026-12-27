package pages

import (
	"encoding/json"
	"io"
	"net/http"
	"net/url"
	"strings"

	"golang.org/x/net/html"
)

// A block such as a heading ends a sentence even without a full stop.
var inline = map[string]bool{"a": true, "b": true, "strong": true, "i": true, "em": true, "span": true, "sup": true, "sub": true, "code": true, "small": true, "abbr": true, "mark": true}

// ReadHTML takes from a page what a crawler that runs no scripts can see, and the lesson text
// that the page's own script would put in place. It also returns the links.
func ReadHTML(address string, status int, header http.Header, body io.Reader) (Page, []string, error) {
	p := Page{URL: address, Status: status, Hreflang: map[string]string{}, Noindex: Noindex(header.Get("X-Robots-Tag"))}
	base, err := url.Parse(address)
	if err != nil {
		return p, nil, err
	}
	root, err := html.Parse(body)
	if err != nil {
		return p, nil, err
	}
	absolute := func(ref string) string {
		u, err := base.Parse(strings.TrimSpace(ref))
		if err != nil {
			return ""
		}
		clean, _ := Clean(u.String())
		return clean
	}
	var links []string
	var text strings.Builder
	var walk func(n *html.Node, inMain bool)
	walk = func(n *html.Node, inMain bool) {
		attr := map[string]string{}
		for _, a := range n.Attr {
			attr[a.Key] = a.Val
		}
		if n.Type == html.TextNode && inMain {
			text.WriteString(strings.ReplaceAll(n.Data, "\n", " "))
		}
		if n.Type == html.ElementNode {
			switch n.Data {
			case "html":
				p.Lang = attr["lang"]
			case "title":
				if n.FirstChild != nil && p.Title == "" {
					p.Title = n.FirstChild.Data
				}
			case "main":
				inMain = true
				p.Content = attr["data-content-id"]
			case "meta":
				if strings.EqualFold(attr["name"], "robots") && Noindex(attr["content"]) {
					p.Noindex = true
				}
			case "link":
				rel := " " + strings.ToLower(attr["rel"]) + " "
				if strings.Contains(rel, " canonical ") && p.Canonical == "" {
					p.Canonical = absolute(attr["href"])
				}
				if strings.Contains(rel, " alternate ") && attr["hreflang"] != "" {
					p.Hreflang[strings.ToLower(attr["hreflang"])] = absolute(attr["href"])
				}
			case "a":
				if to := absolute(attr["href"]); to != "" {
					links = append(links, to)
				}
			case "script":
				if attr["id"] == "lesson" && n.FirstChild != nil {
					var data struct{ Text string }
					if json.Unmarshal([]byte(n.FirstChild.Data), &data) == nil {
						p.Rendered = data.Text
					}
				}
				return
			case "style", "nav", "template":
				if n.Data != "nav" {
					return
				}
				inMain = false
			}
		}
		for c := n.FirstChild; c != nil; c = c.NextSibling {
			walk(c, inMain)
		}
		if n.Type == html.ElementNode && inMain && !inline[n.Data] {
			text.WriteString("\n")
		}
	}
	walk(root, false)
	var lines []string
	for _, line := range strings.Split(text.String(), "\n") {
		if words := strings.Fields(line); len(words) > 0 {
			lines = append(lines, strings.Join(words, " "))
		}
	}
	p.Text = strings.Join(lines, "\n")
	return p, links, nil
}

// Rules are the lines of a robots.txt that hold for all crawlers.
type Rules []struct {
	path  string
	allow bool
}

// ReadRobots keeps the group for user agent *.
func ReadRobots(text string) Rules {
	var out Rules
	ours, open := false, false
	for _, line := range strings.Split(text, "\n") {
		line, _, _ = strings.Cut(line, "#")
		key, value, ok := strings.Cut(line, ":")
		key, value = strings.ToLower(strings.TrimSpace(key)), strings.TrimSpace(value)
		if !ok {
			continue
		}
		switch key {
		case "user-agent":
			if !open {
				ours = false
			}
			open = true
			ours = ours || value == "*"
		case "allow", "disallow":
			open = false
			if ours && value != "" {
				out = append(out, struct {
					path  string
					allow bool
				}{value, key == "allow"})
			}
		}
	}
	return out
}

// Blocks applies the longest rule that fits; on a tie, allow wins.
func (r Rules) Blocks(path string) bool {
	longest, allow := -1, true
	for _, rule := range r {
		if fits(rule.path, path) && (len(rule.path) > longest || len(rule.path) == longest && rule.allow) {
			longest, allow = len(rule.path), rule.allow
		}
	}
	return !allow
}

func fits(rule, path string) bool {
	end := strings.HasSuffix(rule, "$")
	parts := strings.Split(strings.TrimSuffix(rule, "$"), "*")
	if !strings.HasPrefix(path, parts[0]) {
		return false
	}
	rest := path[len(parts[0]):]
	for i, part := range parts[1:] {
		if end && i == len(parts)-2 {
			return strings.HasSuffix(rest, part)
		}
		at := strings.Index(rest, part)
		if at < 0 {
			return false
		}
		rest = rest[at+len(part):]
	}
	return !end || rest == ""
}
