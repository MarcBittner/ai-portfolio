package gate

import (
	"slices"
	"sort"
	"strings"

	tfjson "github.com/hashicorp/terraform-json"
)

// block is a resource block in the configuration, without instance keys: module path and type.name.
type block struct{ module, name string }

func (b block) String() string {
	if b.module == "" {
		return b.name
	}
	return b.module + "." + b.name
}

// ref says that an attribute of a block is computed from another block.
type ref struct {
	to      block
	attr    string // top-level attribute that holds the reference
	sameKey bool   // the expression also uses each.key, each.value or count.index
}

type graph struct {
	refs    map[block][]ref   // what a block reads
	readers map[block][]block // who reads a block
	vars    map[block]map[string][]string
	// viaLocal lists blocks that read a local value. A plan file does not say what a local holds.
	viaLocal []block
}

type module struct {
	path   string
	config *tfjson.ConfigModule
	parent *module
	call   *tfjson.ModuleCall
}

func buildGraph(c *tfjson.Config) *graph {
	g := &graph{refs: map[block][]ref{}, readers: map[block][]block{}, vars: map[block]map[string][]string{}}
	if c != nil && c.RootModule != nil {
		g.walk(&module{config: c.RootModule})
	}
	for from, rs := range g.refs {
		for _, r := range rs {
			if !slices.Contains(g.readers[r.to], from) {
				g.readers[r.to] = append(g.readers[r.to], from)
			}
		}
	}
	for _, r := range g.readers {
		sort.Slice(r, func(i, j int) bool { return r[i].String() < r[j].String() })
	}
	sort.Slice(g.viaLocal, func(i, j int) bool { return g.viaLocal[i].String() < g.viaLocal[j].String() })
	return g
}

func (g *graph) walk(m *module) {
	for _, r := range m.config.Resources {
		name := r.Type + "." + r.Name
		if r.Mode == tfjson.DataResourceMode {
			name = "data." + name
		}
		b := block{m.path, name}
		g.vars[b] = map[string][]string{}
		local := false
		attrs := make([]string, 0, len(r.Expressions))
		for attr := range r.Expressions {
			attrs = append(attrs, attr)
		}
		sort.Strings(attrs)
		for _, attr := range attrs {
			for _, e := range flatten(r.Expressions[attr]) {
				same := false
				for _, x := range e.References {
					same = same || strings.HasPrefix(x, "each.") || strings.HasPrefix(x, "count.")
					if strings.HasPrefix(x, "var.") {
						g.vars[b][attr] = append(g.vars[b][attr], x)
					}
				}
				found, viaLocal := m.resolve(e.References, 0)
				local = local || viaLocal
				for _, to := range found {
					if to != b {
						g.refs[b] = append(g.refs[b], ref{to, attr, same})
					}
				}
			}
		}
		for _, x := range r.DependsOn {
			if to, ok := blockOf(m.path, x); ok {
				g.refs[b] = append(g.refs[b], ref{to: to, attr: "depends_on"})
			}
		}
		if local {
			g.viaLocal = append(g.viaLocal, b)
		}
	}
	for name, call := range m.config.ModuleCalls {
		if call.Module != nil {
			g.walk(m.child(name, call))
		}
	}
}

func (m *module) child(name string, call *tfjson.ModuleCall) *module {
	path := "module." + name
	if m.path != "" {
		path = m.path + "." + path
	}
	return &module{path, call.Module, m, call}
}

func flatten(e *tfjson.Expression) []*tfjson.ExpressionData {
	if e == nil || e.ExpressionData == nil {
		return nil
	}
	out := []*tfjson.ExpressionData{e.ExpressionData}
	for _, nested := range e.NestedBlocks {
		for _, sub := range nested {
			out = append(out, flatten(sub)...)
		}
	}
	return out
}

// resolve follows references through variables and module outputs to the blocks behind them.
func (m *module) resolve(refs []string, depth int) (found []block, viaLocal bool) {
	if depth > 30 {
		return nil, false
	}
	add := func(bs []block, l bool) {
		for _, b := range bs {
			if !slices.Contains(found, b) {
				found = append(found, b)
			}
		}
		viaLocal = viaLocal || l
	}
	for _, r := range refs {
		parts := splitRef(r)
		switch parts[0] {
		case "each", "count", "path", "terraform", "self":
		case "local":
			viaLocal = true
		case "var":
			if m.parent != nil && len(parts) > 1 {
				if e := m.call.Expressions[parts[1]]; e != nil {
					for _, d := range flatten(e) {
						add(m.parent.resolve(d.References, depth+1))
					}
				}
			}
		case "module":
			if len(parts) < 2 {
				continue
			}
			call := m.config.ModuleCalls[parts[1]]
			if call == nil || call.Module == nil {
				continue
			}
			// Terraform lists "module.a.out" and "module.a" together. The short form alone means every output.
			if len(parts) == 2 && slices.ContainsFunc(refs, func(o string) bool { return strings.HasPrefix(o, r+".") }) {
				continue
			}
			for name, out := range call.Module.Outputs {
				if (len(parts) == 2 || parts[2] == name) && out.Expression != nil {
					for _, d := range flatten(out.Expression) {
						add(m.child(parts[1], call).resolve(d.References, depth+1))
					}
				}
			}
		default:
			if b, ok := blockOf(m.path, r); ok {
				add([]block{b}, false)
			}
		}
	}
	return found, viaLocal
}

func blockOf(path, r string) (block, bool) {
	p := splitRef(r)
	if p[0] == "data" && len(p) >= 3 {
		return block{path, strings.Join(p[:3], ".")}, true
	}
	if len(p) >= 2 && p[0] != "module" {
		return block{path, p[0] + "." + p[1]}, true
	}
	return block{}, false
}

// splitRef cuts an address at its dots and drops instance keys, which may hold dots themselves.
func splitRef(s string) []string {
	var out []string
	var cur strings.Builder
	depth, quoted := 0, false
	for i := 0; i < len(s); i++ {
		c := s[i]
		switch {
		case quoted && c == '\\':
			i++
		case c == '"':
			quoted = !quoted
		case quoted:
		case c == '[':
			depth++
		case c == ']':
			depth--
		case depth > 0:
		case c == '.':
			out = append(out, cur.String())
			cur.Reset()
		default:
			cur.WriteByte(c)
		}
	}
	return append(out, cur.String())
}

func blockOfChange(r *tfjson.ResourceChange) block {
	name := r.Type + "." + r.Name
	if r.Mode == tfjson.DataResourceMode {
		name = "data." + name
	}
	return block{strings.Join(splitRef(r.ModuleAddress), "."), name}
}
