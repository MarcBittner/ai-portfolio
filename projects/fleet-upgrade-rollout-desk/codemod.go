package main

import (
	"go/ast"
	"go/format"
	"go/parser"
	"go/token"
	"sort"
	"strings"
)

type edit struct {
	at   int
	text string
}

// rewrite moves one file to the v3 call shape: Get takes a context, and a context is threaded
// up through local callers that do not have one. It returns notes a reviewer should read.
func rewrite(src string) (string, []string, error) {
	var notes []string
	for {
		fs := token.NewFileSet()
		f, err := parser.ParseFile(fs, "service.go", src, parser.ParseComments)
		if err != nil {
			return "", nil, err
		}
		off := func(p token.Pos) int { return fs.Position(p).Offset }
		var edits []edit
		need := map[string]bool{}
		for _, d := range f.Decls {
			fn, ok := d.(*ast.FuncDecl)
			if !ok || fn.Body == nil {
				continue
			}
			has := hasCtx(fn)
			ast.Inspect(fn.Body, func(n ast.Node) bool {
				c, ok := n.(*ast.CallExpr)
				if !ok {
					return true
				}
				if sel, ok := c.Fun.(*ast.SelectorExpr); ok && sel.Sel.Name == "Get" && len(c.Args) == 1 {
					edits = append(edits, edit{off(c.Lparen) + 1, "ctx, "})
					if !has {
						need[fn.Name.Name] = true
					}
				}
				return true
			})
		}
		for _, d := range f.Decls {
			fn, ok := d.(*ast.FuncDecl)
			if !ok || fn.Body == nil {
				continue
			}
			if need[fn.Name.Name] {
				sep := ""
				if len(fn.Type.Params.List) > 0 {
					sep = ", "
				}
				edits = append(edits, edit{off(fn.Type.Params.Opening) + 1, "ctx context.Context" + sep})
				if fn.Name.IsExported() {
					notes = append(notes, "Exported function "+fn.Name.Name+" now takes a context. Check callers outside this file.")
				}
			}
		}
		// Local callers of functions that just gained a context parameter.
		for _, d := range f.Decls {
			fn, ok := d.(*ast.FuncDecl)
			if !ok || fn.Body == nil {
				continue
			}
			ast.Inspect(fn.Body, func(n ast.Node) bool {
				c, ok := n.(*ast.CallExpr)
				if !ok {
					return true
				}
				if id, ok := c.Fun.(*ast.Ident); ok && need[id.Name] {
					sep := ""
					if len(c.Args) > 0 {
						sep = ", "
					}
					edits = append(edits, edit{off(c.Lparen) + 1, "ctx" + sep})
					if !hasCtx(fn) && !need[fn.Name.Name] {
						need[fn.Name.Name] = true
						sep2 := ""
						if len(fn.Type.Params.List) > 0 {
							sep2 = ", "
						}
						edits = append(edits, edit{off(fn.Type.Params.Opening) + 1, "ctx context.Context" + sep2})
						if fn.Name.IsExported() {
							notes = append(notes, "Exported function "+fn.Name.Name+" now takes a context. Check callers outside this file.")
						}
					}
				}
				return true
			})
		}
		if len(need) > 0 && !strings.Contains(src, "\"context\"") {
			i := strings.Index(src, "import (")
			edits = append(edits, edit{i + len("import ("), "\n\t\"context\"\n"})
		}
		sort.SliceStable(edits, func(i, j int) bool { return edits[i].at > edits[j].at })
		for _, e := range edits {
			src = src[:e.at] + e.text + src[e.at:]
		}
		out, err := format.Source([]byte(src))
		if err != nil {
			return "", nil, err
		}
		return string(out), notes, nil
	}
}

func hasCtx(fn *ast.FuncDecl) bool {
	for _, p := range fn.Type.Params.List {
		for _, n := range p.Names {
			if n.Name == "ctx" {
				return true
			}
		}
	}
	return false
}

// keepTimeout states the old 30 second default explicitly, the repair for a rolled back canary.
func keepTimeout(src string) string {
	return strings.Replace(src, "httpkit.New()", "httpkit.New(httpkit.Timeout(httpkit.Seconds(30)))", 1)
}

func diff(a, b string) []string {
	x, y := strings.Split(strings.TrimRight(a, "\n"), "\n"), strings.Split(strings.TrimRight(b, "\n"), "\n")
	l := make([][]int, len(x)+1)
	for i := range l {
		l[i] = make([]int, len(y)+1)
	}
	for i := len(x) - 1; i >= 0; i-- {
		for j := len(y) - 1; j >= 0; j-- {
			if x[i] == y[j] {
				l[i][j] = l[i+1][j+1] + 1
			} else {
				l[i][j] = max(l[i+1][j], l[i][j+1])
			}
		}
	}
	var out []string
	i, j := 0, 0
	for i < len(x) || j < len(y) {
		switch {
		case i < len(x) && j < len(y) && x[i] == y[j]:
			out = append(out, "  "+x[i])
			i, j = i+1, j+1
		case i < len(x) && (j == len(y) || l[i+1][j] >= l[i][j+1]):
			out = append(out, "- "+x[i])
			i++
		default:
			out = append(out, "+ "+y[j])
			j++
		}
	}
	return out
}
