package provider

import (
	"context"
	"fmt"
	"net/netip"
	"slices"
	"strconv"
	"strings"

	"github.com/hashicorp/terraform-plugin-framework/schema/validator"
)

type text struct {
	what string
	ok   func(string) bool
}

func (t text) Description(context.Context) string         { return t.what }
func (t text) MarkdownDescription(context.Context) string { return t.what }

func (t text) ValidateString(_ context.Context, req validator.StringRequest, resp *validator.StringResponse) {
	if req.ConfigValue.IsNull() || req.ConfigValue.IsUnknown() || t.ok(req.ConfigValue.ValueString()) {
		return
	}
	resp.Diagnostics.AddAttributeError(req.Path, "Invalid value", fmt.Sprintf("%q is not %s", req.ConfigValue.ValueString(), t.what))
}

type rule struct {
	what string
	ok   func(string) bool
}

func check(r rule) []validator.String { return []validator.String{text{r.what, r.ok}} }

var (
	cidr = rule{"an IPv4 range such as 10.20.0.0/16", func(s string) bool {
		p, err := netip.ParsePrefix(s)
		return err == nil && p.Addr().Is4() && p.Masked() == p
	}}
	ipv4 = rule{"an IPv4 address", func(s string) bool {
		a, err := netip.ParseAddr(s)
		return err == nil && a.Is4()
	}}
	portRange = rule{`a port, a range such as 1000-2000, or "any"`, func(s string) bool {
		if s == "any" {
			return true
		}
		a, b, ranged := strings.Cut(s, "-")
		if !ranged {
			b = a
		}
		lo, err1 := strconv.ParseUint(a, 10, 16)
		hi, err2 := strconv.ParseUint(b, 10, 16)
		return err1 == nil && err2 == nil && lo <= hi
	}}
)

func oneOf(values ...string) []validator.String {
	return check(rule{"one of " + strings.Join(values, ", "), func(s string) bool { return slices.Contains(values, s) }})
}

type number struct{ lo, hi int64 }

func (n number) Description(context.Context) string {
	return fmt.Sprintf("between %d and %d", n.lo, n.hi)
}
func (n number) MarkdownDescription(ctx context.Context) string { return n.Description(ctx) }

func (n number) ValidateInt64(ctx context.Context, req validator.Int64Request, resp *validator.Int64Response) {
	if req.ConfigValue.IsNull() || req.ConfigValue.IsUnknown() {
		return
	}
	if v := req.ConfigValue.ValueInt64(); v < n.lo || v > n.hi {
		resp.Diagnostics.AddAttributeError(req.Path, "Invalid value", fmt.Sprintf("%d is not %s", v, n.Description(ctx)))
	}
}

func between(lo, hi int64) []validator.Int64 { return []validator.Int64{number{lo, hi}} }
