// Package review checks agent-written Go for money-path defects with the parser, so the verdict never depends on a model.
package review

import (
	"go/ast"
	"go/parser"
	"go/token"
	"regexp"
	"sort"
	"strings"
)

type Finding struct {
	ID     string `json:"id"`
	Line   int    `json:"line"`
	Title  string `json:"title"`
	Detail string `json:"detail"`
}

type Result struct {
	Findings []Finding `json:"findings"`
	Verdict  string    `json:"verdict"`
	Reason   string    `json:"reason"`
}

var moneyName = regexp.MustCompile(`(?i)amount|price|total|fee|charge|rebate|balance|fare`)

var chargeCalls = map[string]bool{"Charge": true, "Capture": true, "Pay": true}

func isFloat(e ast.Expr) bool {
	id, ok := e.(*ast.Ident)
	return ok && (id.Name == "float64" || id.Name == "float32")
}

func calledName(e ast.Expr) string {
	call, ok := e.(*ast.CallExpr)
	if !ok {
		return ""
	}
	if sel, ok := call.Fun.(*ast.SelectorExpr); ok {
		return sel.Sel.Name
	}
	return ""
}

func Check(src string) (Result, error) {
	if !strings.Contains(src, "package ") {
		src = "package x\n" + src
	}
	fset := token.NewFileSet()
	f, err := parser.ParseFile(fset, "agent.go", src, 0)
	if err != nil {
		return Result{}, err
	}
	seen := map[string]bool{}
	var fs []Finding
	add := func(id string, pos token.Pos, title, detail string) {
		line := fset.Position(pos).Line
		k := id + ":" + string(rune(line))
		if !seen[k] {
			seen[k] = true
			fs = append(fs, Finding{id, line, title, detail})
		}
	}
	ast.Inspect(f, func(n ast.Node) bool {
		switch x := n.(type) {
		case *ast.Field:
			for _, nm := range x.Names {
				if isFloat(x.Type) && moneyName.MatchString(nm.Name) {
					add("MP-1", nm.Pos(), "money held as a float", nm.Name+" is a floating-point number; use integer minor units")
				}
			}
		case *ast.ValueSpec:
			for _, nm := range x.Names {
				if isFloat(x.Type) && moneyName.MatchString(nm.Name) {
					add("MP-1", nm.Pos(), "money held as a float", nm.Name+" is a floating-point number; use integer minor units")
				}
			}
		case *ast.CallExpr:
			if sel, ok := x.Fun.(*ast.SelectorExpr); ok && sel.Sel.Name == "ParseFloat" {
				add("MP-1", x.Pos(), "money held as a float", "ParseFloat turns a decimal amount into a float")
			}
		case *ast.FuncDecl:
			if x.Body != nil {
				funcChecks(x, add)
			}
		}
		return true
	})
	sort.Slice(fs, func(i, j int) bool { return fs[i].Line < fs[j].Line })
	if fs == nil {
		fs = []Finding{}
	}
	return verdict(fs), nil
}

func funcChecks(fn *ast.FuncDecl, add func(string, token.Pos, string, string)) {
	var idemAt token.Pos = token.NoPos
	ast.Inspect(fn, func(n ast.Node) bool {
		if id, ok := n.(*ast.Ident); ok && strings.Contains(strings.ToLower(id.Name), "idem") && (idemAt == token.NoPos || id.Pos() < idemAt) {
			idemAt = id.Pos()
		}
		return true
	})
	for _, st := range fn.Body.List {
		ast.Inspect(st, func(n ast.Node) bool {
			switch x := n.(type) {
			case *ast.ExprStmt:
				if chargeCalls[calledName(x.X)] {
					add("MP-3", x.Pos(), "charge result ignored", "the error from "+calledName(x.X)+" is dropped, so a failed charge looks like success")
				}
			case *ast.AssignStmt:
				if len(x.Rhs) == 1 && chargeCalls[calledName(x.Rhs[0])] {
					if last, ok := x.Lhs[len(x.Lhs)-1].(*ast.Ident); ok && last.Name == "_" {
						add("MP-3", x.Pos(), "charge result ignored", "the error from "+calledName(x.Rhs[0])+" is assigned to _")
					}
				}
			}
			if name := calledName2(n); chargeCalls[name] && (idemAt == token.NoPos || idemAt > n.Pos()) {
				add("MP-2", n.Pos(), "charge without idempotency key", name+" runs before any idempotency check, so a client retry charges twice")
			}
			return true
		})
	}
}

func calledName2(n ast.Node) string {
	if c, ok := n.(*ast.CallExpr); ok {
		return calledName(c)
	}
	return ""
}

func verdict(fs []Finding) Result {
	r := Result{Findings: fs}
	structural, patchable := false, false
	for _, f := range fs {
		if f.ID == "MP-1" || f.ID == "MP-2" {
			structural = true
		} else {
			patchable = true
		}
	}
	switch {
	case structural:
		r.Verdict, r.Reason = "discard", "the money representation or retry handling is wrong at the root; patching leaves the same design, so re-specify and regenerate"
	case patchable:
		r.Verdict, r.Reason = "patch", "the design is sound and one line needs fixing by a human before merge"
	default:
		r.Verdict, r.Reason = "review", "no money-path rule fired; a human still reads it and the test plan has to pass"
	}
	return r
}
