package pages

import (
	"net/http"
	"strings"
	"testing"
)

func TestReadCSV(t *testing.T) {
	got, err := ReadCSV(strings.NewReader("\ufeffURL,Lang,Text,robots,hreflang,sitemap,searches,extra\n" +
		"https://A.example/x#top,es,\"uno, dos\",\"noindex, follow\",es=https://a.example/x en=https://a.example/y,yes,120,z\n"))
	if err != nil {
		t.Fatal(err)
	}
	p := got[0]
	if p.URL != "https://a.example/x" || !p.Noindex || !p.Sitemap || p.Searches != 120 || p.Status != 200 || p.Hreflang["en"] != "https://a.example/y" || p.Text != "uno, dos" {
		t.Errorf("read %+v", p)
	}
}

func TestReadCSVSaysWhatIsWrong(t *testing.T) {
	head := "url,lang,text,searches,blocked,canonical,hreflang\n"
	for in, want := range map[string]string{
		"":                                      "empty",
		"url,lang\nhttps://a.example/,en\n":     `no column "text"`,
		head:                                    "no address below",
		head + "/x,en,t\n":                      "line 2: \"/x\" is not a full",
		head + "https://a.example/,,t\n":        "line 2: lang is empty",
		head + "https://a.example/,en,t,many\n": "line 2: searches is \"many\"",
		head + "https://a.example/,en,t,1,maybe\n":                        "line 2: blocked is \"maybe\"",
		head + "https://a.example/,en,t,1,no,here\n":                      "line 2: canonical",
		head + "https://a.example/,en,t,1,no,,es\n":                       "line 2: hreflang",
		head + "https://a.example/,en,\"t\nu\"\nhttps://A.example,en,t\n": "line 4: https://a.example/ is already on line 2",
		head + "https://a.example/,en,\"open\n":                           "not a CSV",
	} {
		if _, err := ReadCSV(strings.NewReader(in)); err == nil || !strings.Contains(err.Error(), want) {
			t.Errorf("%q: got %v, want %q", in, err, want)
		}
	}
}

func TestReadHTML(t *testing.T) {
	page := `<html lang="es"><head><title>T</title><link rel="canonical" href="/a"><link rel="alternate" hreflang="EN" href="https://x.example/a">
	<meta name="robots" content="noindex"></head><body><nav><a href="/b">B</a></nav><main data-content-id="c1"><h1>Uno</h1><p>d<b>o</b>s</p><script>no()</script></main>
	<script id="lesson" type="application/json">{"text":"Uno dos tres cuatro"}</script></body></html>`
	p, links, err := ReadHTML("https://x.example/es/a", 200, http.Header{}, strings.NewReader(page))
	if err != nil || p.Lang != "es" || p.Canonical != "https://x.example/a" || p.Hreflang["en"] != "https://x.example/a" || !p.Noindex ||
		p.Text != "Uno\ndos" || !p.Shell() || p.Body() != "Uno dos tres cuatro" || p.Content != "c1" || len(links) != 1 || links[0] != "https://x.example/b" {
		t.Errorf("read %+v, links %v, %v", p, links, err)
	}
	if p, _, _ := ReadHTML("https://x.example/", 200, http.Header{"X-Robots-Tag": {"noindex"}}, strings.NewReader("")); !p.Noindex {
		t.Error("the header is not read")
	}
}

func TestRobots(t *testing.T) {
	r := ReadRobots("User-agent: SomeBot\nDisallow: /\n\nUser-agent: a\nUser-agent: *\nDisallow: /print/ # copies\nAllow: /print/fine\nDisallow: /*/old$\nDisallow:\n")
	for path, want := range map[string]bool{"/": false, "/print/x": true, "/print/fine": false, "/a/old": true, "/a/older": false} {
		if r.Blocks(path) != want {
			t.Errorf("%s: blocked %v, want %v", path, !want, want)
		}
	}
}
