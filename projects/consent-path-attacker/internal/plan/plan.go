// Package plan works out which call gives which value to which later call.
package plan

import (
	"strings"

	"consentpath/internal/openapi"
)

const (
	BySchema = "schema" // both sides name the same schema
	ByName   = "name"   // same field name and type
	ByGuess  = "guess"  // an "id" matched to a field by the name of its collection
)

type Edge struct {
	From   string `json:"from"`
	Output string `json:"output"` // header:ETag or body:session_id
	To     string `json:"to"`
	Input  string `json:"input"`
	How    string `json:"how"`
}

type Graph struct {
	Edges []Edge `json:"edges"`
	// Open lists required inputs that nothing gives and that have no example or list of values.
	Open []Missing `json:"open"`
}

type Missing struct {
	Call  string `json:"call"`
	Input string `json:"input"`
}

func Build(d *openapi.Doc) Graph {
	g := Graph{Edges: []Edge{}, Open: []Missing{}}
	for _, to := range d.Ops {
		for _, in := range to.Inputs {
			if len(in.Enum) > 0 {
				continue
			}
			edges := match(d, to, in)
			g.Edges = append(g.Edges, edges...)
			if len(edges) == 0 && in.Required && len(in.Examples) == 0 {
				g.Open = append(g.Open, Missing{to.ID, in.Key()})
			}
		}
	}
	return g
}

func match(d *openapi.Doc, to *openapi.Op, in openapi.Input) []Edge {
	var bySchema, byName, byGuess []Edge
	for _, from := range d.Ops {
		for _, out := range from.Outputs {
			if len(out.Enum) > 0 || out.Type == "boolean" {
				continue
			}
			e := Edge{From: from.ID, Output: out.In + ":" + out.Path, To: to.ID, Input: in.Key()}
			switch {
			case in.Ref != "" && in.Ref == out.Ref:
				e.How = BySchema
				bySchema = append(bySchema, e)
			case !sameType(in.Schema, out.Schema):
			case norm(in.Name()) == norm(out.Name()) && !vague(in.Name()):
				e.How = ByName
				byName = append(byName, e)
			case idOf(to.Path, in) != "" && idOf(to.Path, in) == ownerOf(from.Path, out):
				e.How = ByGuess
				byGuess = append(byGuess, e)
			}
		}
	}
	switch {
	case bySchema != nil:
		return bySchema
	case byName != nil:
		return byName
	}
	return byGuess
}

func sameType(a, b openapi.Schema) bool {
	return (a.Type == b.Type || a.Type == "" || b.Type == "") && (a.Format == b.Format || a.Format == "" || b.Format == "")
}

func norm(s string) string {
	return strings.ToLower(strings.NewReplacer("_", "", "-", "", ".", "").Replace(s))
}

func vague(name string) bool {
	switch norm(name) {
	case "id", "name", "type", "status", "code", "result", "value", "message", "description", "title", "state":
		return true
	}
	return false
}

func singular(s string) string {
	s = norm(s)
	switch {
	case strings.HasSuffix(s, "ies"):
		return s[:len(s)-3] + "y"
	case strings.HasSuffix(s, "sses"), strings.HasSuffix(s, "xes"), strings.HasSuffix(s, "ches"), strings.HasSuffix(s, "shes"):
		return s[:len(s)-2]
	case strings.HasSuffix(s, "s") && !strings.HasSuffix(s, "ss"):
		return s[:len(s)-1]
	}
	return s
}

// idOf names the thing an input identifies: "consent" for {id} in /consents/{id} and for consent_id.
func idOf(path string, in openapi.Input) string {
	name := norm(in.Name())
	if name != "id" {
		if s, ok := strings.CutSuffix(name, "id"); ok {
			return singular(s)
		}
		return ""
	}
	if in.In != "path" {
		return ""
	}
	before, _, _ := strings.Cut(path, "{"+in.Path+"}")
	return lastWord(before)
}

func ownerOf(path string, out openapi.Output) string {
	name := norm(out.Name())
	if name != "id" {
		if s, ok := strings.CutSuffix(name, "id"); ok {
			return singular(s)
		}
		return ""
	}
	parts := strings.Split(out.Path, ".")
	for i := len(parts) - 2; i >= 0; i-- {
		if parts[i] != "0" && parts[i] != "data" && parts[i] != "items" {
			return singular(parts[i])
		}
	}
	for strings.HasSuffix(path, "}") {
		path = path[:strings.LastIndex(path, "/")]
	}
	return lastWord(path)
}

func lastWord(path string) string {
	path = strings.TrimSuffix(path, "/")
	return singular(path[strings.LastIndex(path, "/")+1:])
}

// Sources finds the answers that give a value with this name, for example the consent_id a mailbox needs.
func Sources(d *openapi.Doc, name string) []Edge {
	return match(d, &openapi.Op{}, openapi.Input{In: "query", Path: name, Schema: openapi.Schema{Type: "string"}})
}
