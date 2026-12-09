package main

import (
	"errors"
	"regexp"
	"strings"
)

type Req struct {
	Tenant  string
	Profile string
	Allow   []string
}

var aliases = map[string]string{
	"linux": "linux-dev", "dev": "linux-dev", "shell": "linux-dev", "linux-dev": "linux-dev", "sandbox": "linux-dev",
	"browser": "browser", "chrome": "browser", "headless": "browser",
	"build": "build-runner", "builder": "build-runner", "runner": "build-runner", "ci": "build-runner", "build-runner": "build-runner",
}

var (
	tenantRe = regexp.MustCompile(`^[a-z][a-z0-9-]{1,20}$`)
	hostRe   = regexp.MustCompile(`^[a-z0-9][a-z0-9.-]*\.[a-z]{2,}$`)
)

// ParseLine turns "browser for acme allow pypi.org,github.com" into a request. Anything it cannot place is refused, never guessed.
func ParseLine(line string) (Req, error) {
	line = strings.ToLower(strings.TrimSpace(line))
	if line == "" {
		return Req{}, errors.New("empty request")
	}
	if len(line) > 200 {
		return Req{}, errors.New("request longer than 200 characters")
	}
	toks := strings.Fields(strings.NewReplacer(",", " , ").Replace(line))
	var r Req
	for i := 0; i < len(toks); i++ {
		switch t := toks[i]; t {
		case "for", "tenant":
			if i+1 >= len(toks) {
				return Req{}, errors.New("no tenant name after \"" + t + "\"")
			}
			i++
			r.Tenant = toks[i]
		case "allow":
			for i+1 < len(toks) && toks[i+1] != "for" && toks[i+1] != "tenant" {
				i++
				if toks[i] == "," {
					continue
				}
				if !hostRe.MatchString(toks[i]) {
					return Req{}, errors.New("not a hostname in the allow list: " + toks[i])
				}
				r.Allow = append(r.Allow, toks[i])
			}
		case ",", "a", "an", "start", "give", "me", "new", "with", "and", "the", "please", "sandbox":
		default:
			if p, ok := aliases[t]; ok && r.Profile == "" {
				r.Profile = p
			} else if !ok {
				return Req{}, errors.New("do not know what \"" + t + "\" means here (types: linux, browser, build)")
			}
		}
	}
	if r.Profile == "" {
		if strings.Contains(" "+line+" ", " sandbox ") {
			r.Profile = "linux-dev"
		} else {
			return Req{}, errors.New("no sandbox type found (try linux, browser or build)")
		}
	}
	if !tenantRe.MatchString(r.Tenant) {
		return Req{}, errors.New("tenant name missing or invalid (say \"for acme\")")
	}
	if len(r.Allow) > 5 {
		return Req{}, errors.New("at most 5 allowed hosts")
	}
	return r, nil
}
