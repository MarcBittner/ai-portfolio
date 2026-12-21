package portal

import (
	"fmt"
	"strconv"
	"strings"
	"unicode"
)

// A small GraphQL executor: queries, mutations, aliases, arguments, variables, nested selections and __typename.
// Fragments, directives and introspection are not supported and are rejected with an error.

type Args map[string]any

type Resolver func(Args) (any, error)

// Lazy is an object field computed on demand, so a query only pays for the fields it selects.
type Lazy func(Args) any

type field struct {
	alias, name string
	args        Args
	sel         []*field
}

type parser struct {
	toks []string
	pos  int
	vars map[string]any
}

func tokenize(src string) ([]string, error) {
	var out []string
	rs := []rune(src)
	for i := 0; i < len(rs); {
		c := rs[i]
		switch {
		case c == '#':
			for i < len(rs) && rs[i] != '\n' {
				i++
			}
		case unicode.IsSpace(c) || c == ',':
			i++
		case strings.ContainsRune("{}()[]:$!=", c):
			out = append(out, string(c))
			i++
		case c == '.':
			return nil, fmt.Errorf("fragments are not supported")
		case c == '"':
			j := i + 1
			for j < len(rs) && rs[j] != '"' {
				if rs[j] == '\\' {
					j++
				}
				j++
			}
			if j >= len(rs) {
				return nil, fmt.Errorf("unterminated string")
			}
			s, err := strconv.Unquote(string(rs[i : j+1]))
			if err != nil {
				return nil, fmt.Errorf("bad string literal")
			}
			out = append(out, "\""+s)
			i = j + 1
		case unicode.IsLetter(c) || c == '_' || unicode.IsDigit(c) || c == '-':
			j := i
			for j < len(rs) && (unicode.IsLetter(rs[j]) || unicode.IsDigit(rs[j]) || strings.ContainsRune("_-.", rs[j])) {
				j++
			}
			out = append(out, string(rs[i:j]))
			i = j
		default:
			return nil, fmt.Errorf("unexpected character %q", c)
		}
	}
	return out, nil
}

func (p *parser) peek() string {
	if p.pos < len(p.toks) {
		return p.toks[p.pos]
	}
	return ""
}

func (p *parser) next() string {
	t := p.peek()
	p.pos++
	return t
}

func (p *parser) expect(t string) error {
	if g := p.next(); g != t {
		return fmt.Errorf("expected %q, got %q", t, g)
	}
	return nil
}

func isName(t string) bool {
	return t != "" && (unicode.IsLetter(rune(t[0])) || t[0] == '_')
}

func (p *parser) selection() ([]*field, error) {
	if err := p.expect("{"); err != nil {
		return nil, err
	}
	var out []*field
	for p.peek() != "}" {
		if p.peek() == "" {
			return nil, fmt.Errorf("unexpected end of query")
		}
		name := p.next()
		if !isName(name) {
			return nil, fmt.Errorf("expected a field name, got %q", name)
		}
		f := &field{name: name, alias: name, args: Args{}}
		if p.peek() == ":" {
			p.next()
			f.name = p.next()
			if !isName(f.name) {
				return nil, fmt.Errorf("expected a field name after alias, got %q", f.name)
			}
		}
		if p.peek() == "(" {
			p.next()
			for p.peek() != ")" {
				k := p.next()
				if !isName(k) {
					return nil, fmt.Errorf("expected an argument name, got %q", k)
				}
				if err := p.expect(":"); err != nil {
					return nil, err
				}
				v, err := p.value()
				if err != nil {
					return nil, err
				}
				f.args[k] = v
			}
			p.next()
		}
		if p.peek() == "{" {
			sub, err := p.selection()
			if err != nil {
				return nil, err
			}
			f.sel = sub
		}
		out = append(out, f)
	}
	p.next()
	return out, nil
}

func (p *parser) value() (any, error) {
	t := p.next()
	switch {
	case t == "$":
		n := p.next()
		v, ok := p.vars[n]
		if !ok {
			return nil, fmt.Errorf("variable $%s was not provided", n)
		}
		return v, nil
	case strings.HasPrefix(t, "\""):
		return t[1:], nil
	case t == "true":
		return true, nil
	case t == "false":
		return false, nil
	case t == "null":
		return nil, nil
	case t == "[":
		list := []any{}
		for p.peek() != "]" {
			if p.peek() == "" {
				return nil, fmt.Errorf("unterminated list")
			}
			v, err := p.value()
			if err != nil {
				return nil, err
			}
			list = append(list, v)
		}
		p.next()
		return list, nil
	case t != "" && (unicode.IsDigit(rune(t[0])) || t[0] == '-'):
		if n, err := strconv.Atoi(t); err == nil {
			return n, nil
		}
		if f, err := strconv.ParseFloat(t, 64); err == nil {
			return f, nil
		}
		return nil, fmt.Errorf("bad number %q", t)
	case isName(t):
		return t, nil
	}
	return nil, fmt.Errorf("unexpected %q in value", t)
}

func parseOperation(src string, vars map[string]any) (kind string, sel []*field, err error) {
	toks, err := tokenize(src)
	if err != nil {
		return "", nil, err
	}
	p := &parser{toks: toks, vars: vars}
	kind = "query"
	if t := p.peek(); t == "query" || t == "mutation" {
		kind = p.next()
		if isName(p.peek()) {
			p.next()
		}
		if p.peek() == "(" {
			depth := 0
			for {
				t := p.next()
				if t == "" {
					return "", nil, fmt.Errorf("unterminated variable definitions")
				}
				if t == "(" {
					depth++
				}
				if t == ")" {
					depth--
					if depth == 0 {
						break
					}
				}
			}
		}
	}
	sel, err = p.selection()
	if err != nil {
		return "", nil, err
	}
	if p.peek() != "" {
		return "", nil, fmt.Errorf("unexpected %q after the operation", p.peek())
	}
	return kind, sel, nil
}

type Schema struct {
	Query    map[string]Resolver
	Mutation map[string]Resolver
}

type Response struct {
	Data   map[string]any `json:"data,omitempty"`
	Errors []GQLError     `json:"errors,omitempty"`
}

type GQLError struct {
	Message string   `json:"message"`
	Path    []string `json:"path,omitempty"`
}

func (s *Schema) Execute(src string, vars map[string]any) Response {
	kind, sel, err := parseOperation(src, vars)
	if err != nil {
		return Response{Errors: []GQLError{{Message: err.Error()}}}
	}
	roots := s.Query
	if kind == "mutation" {
		roots = s.Mutation
	}
	data := map[string]any{}
	var errs []GQLError
	for _, f := range sel {
		if f.name == "__typename" {
			data[f.alias] = strings.ToUpper(kind[:1]) + kind[1:]
			continue
		}
		r, ok := roots[f.name]
		if !ok {
			errs = append(errs, GQLError{Message: fmt.Sprintf("cannot query field %q on %s", f.name, kind), Path: []string{f.alias}})
			data[f.alias] = nil
			continue
		}
		v, err := r(f.args)
		if err != nil {
			errs = append(errs, GQLError{Message: err.Error(), Path: []string{f.alias}})
			data[f.alias] = nil
			continue
		}
		out, ferrs := project(v, f.sel, []string{f.alias})
		errs = append(errs, ferrs...)
		data[f.alias] = out
	}
	return Response{Data: data, Errors: errs}
}

func project(v any, sel []*field, path []string) (any, []GQLError) {
	switch x := v.(type) {
	case nil:
		return nil, nil
	case []any:
		out := make([]any, len(x))
		var errs []GQLError
		for i, e := range x {
			o, es := project(e, sel, append(append([]string{}, path...), strconv.Itoa(i)))
			out[i] = o
			errs = append(errs, es...)
		}
		return out, errs
	case map[string]any:
		if len(sel) == 0 {
			return nil, []GQLError{{Message: "an object field needs a selection", Path: path}}
		}
		out := map[string]any{}
		var errs []GQLError
		for _, f := range sel {
			p := append(append([]string{}, path...), f.alias)
			if f.name == "__typename" {
				t, _ := x["__typename"].(string)
				out[f.alias] = t
				continue
			}
			raw, ok := x[f.name]
			if !ok {
				errs = append(errs, GQLError{Message: fmt.Sprintf("cannot query field %q", f.name), Path: p})
				out[f.alias] = nil
				continue
			}
			if lz, ok := raw.(Lazy); ok {
				raw = lz(f.args)
			}
			o, es := project(raw, f.sel, p)
			out[f.alias] = o
			errs = append(errs, es...)
		}
		return out, errs
	default:
		if len(sel) > 0 {
			return nil, []GQLError{{Message: "a scalar field cannot have a selection", Path: path}}
		}
		return v, nil
	}
}
