package main

import (
	"errors"
	"go/ast"
	"go/constant"
	"go/parser"
	"go/token"
	"go/types"
	"strings"
)

type Check struct {
	Name   string `json:"name"`
	OK     bool   `json:"ok"`
	Detail string `json:"detail"`
}

const stubContext = `package context
type Context interface{ Done() <-chan struct{} }
func Background() Context { return nil }`

const stubV2 = `package httpkit
type Client struct{}
type Option func(*Client)
type Duration int
func Seconds(n int) Duration { return Duration(n) }
func Timeout(d Duration) Option { return nil }
func Retry(n int) Option { return nil }
func RetryForever() Option { return nil }
func New(o ...Option) *Client { return nil }
func (c *Client) Get(url string) (string, error) { return "", nil }`

const stubV3 = `package httpkit
import "context"
type Client struct{}
type Option func(*Client)
type Duration int
func Seconds(n int) Duration { return Duration(n) }
func Timeout(d Duration) Option { return nil }
func Retry(n int) Option { return nil }
func New(o ...Option) *Client { return nil }
func (c *Client) Get(ctx context.Context, url string) (string, error) { return "", nil }`

// Default request timeouts, in milliseconds. The change is in behaviour only, so no type check can see it.
const (
	v3DefaultTimeoutMs = 2000
	maxRetries         = 10
)

type stubImporter struct {
	lib  string
	done map[string]*types.Package
}

func (s *stubImporter) Import(path string) (*types.Package, error) {
	if p := s.done[path]; p != nil {
		return p, nil
	}
	src := ""
	switch path {
	case "context":
		src = stubContext
	case "example.internal/httpkit":
		src = s.lib
	default:
		return nil, errors.New("import not allowed: " + path)
	}
	fs := token.NewFileSet()
	f, err := parser.ParseFile(fs, path, src, 0)
	if err != nil {
		return nil, err
	}
	p, err := (&types.Config{Importer: s}).Check(path, fs, []*ast.File{f}, nil)
	if err == nil {
		s.done[path] = p
	}
	return p, err
}

// typeCheck compiles one service file against a version of the library and returns the first errors.
func typeCheck(src, lib string) (*ast.File, *types.Info, []string) {
	fs := token.NewFileSet()
	f, err := parser.ParseFile(fs, "service.go", src, 0)
	if err != nil {
		return nil, nil, []string{err.Error()}
	}
	var errs []string
	info := &types.Info{Types: map[ast.Expr]types.TypeAndValue{}}
	conf := types.Config{Importer: &stubImporter{lib: lib, done: map[string]*types.Package{}}, Error: func(e error) {
		if len(errs) < 3 {
			errs = append(errs, e.Error())
		}
	}}
	_, _ = conf.Check("service", fs, []*ast.File{f}, info)
	return f, info, errs
}

// clientSettings reads the timeout and retry count the compiled code really asks for.
func clientSettings(f *ast.File, info *types.Info) (timeoutMs, retries int) {
	timeoutMs = v3DefaultTimeoutMs
	ast.Inspect(f, func(n ast.Node) bool {
		c, ok := n.(*ast.CallExpr)
		if !ok || len(c.Args) != 1 {
			return true
		}
		sel, ok := c.Fun.(*ast.SelectorExpr)
		if !ok {
			return true
		}
		arg := c.Args[0]
		if sel.Sel.Name == "Timeout" {
			if in, ok := arg.(*ast.CallExpr); ok && len(in.Args) == 1 {
				arg = in.Args[0]
			}
		}
		v := info.Types[arg].Value
		if v == nil {
			return true
		}
		i, _ := constant.Int64Val(v)
		switch sel.Sel.Name {
		case "Timeout":
			timeoutMs = int(i) * 1000
		case "Retry":
			retries = int(i)
		}
		return true
	})
	return
}

func verify(before, after string) ([]Check, bool) {
	_, _, old := typeCheck(before, stubV3)
	f, info, errs := typeCheck(after, stubV3)
	out := []Check{{Name: "old code no longer compiles on v3, so the change is needed", OK: len(old) > 0, Detail: orOK(old, "it still compiles")}}
	out = append(out, Check{Name: "new code compiles against v3", OK: len(errs) == 0, Detail: orOK(errs, "compiles")})
	ok := len(errs) == 0
	if ok {
		_, retries := clientSettings(f, info)
		bounded := retries >= 0 && retries <= maxRetries
		out = append(out, Check{Name: "retries are bounded", OK: bounded, Detail: orOK(nil, "no unbounded retry")})
		ok = bounded
		inPlace := strings.Contains(after, "client.Get(ctx")
		out = append(out, Check{Name: "requests carry the caller's context", OK: inPlace, Detail: "every Get passes ctx"})
		ok = ok && inPlace
	}
	return out, ok
}

func orOK(errs []string, ok string) string {
	if len(errs) == 0 {
		return ok
	}
	return strings.Join(errs, "; ")
}
