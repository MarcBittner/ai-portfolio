package provider

import (
	"encoding/json"

	"github.com/hashicorp/terraform-plugin-framework/resource"
	"github.com/hashicorp/terraform-plugin-framework/resource/schema"
	"github.com/hashicorp/terraform-plugin-framework/resource/schema/planmodifier"
	"github.com/hashicorp/terraform-plugin-framework/resource/schema/stringplanmodifier"
	"github.com/hashicorp/terraform-plugin-framework/types"

	"cutoffcheck/internal/netmodel"
)

// common is what every resource has: it is known on its device by name.
func common(description string, more map[string]schema.Attribute) schema.Schema {
	replace := []planmodifier.String{stringplanmodifier.RequiresReplace()}
	more["id"] = schema.StringAttribute{Computed: true, PlanModifiers: []planmodifier.String{stringplanmodifier.UseStateForUnknown()}}
	more["device"] = schema.StringAttribute{Required: true, PlanModifiers: replace}
	more["name"] = schema.StringAttribute{Required: true, PlanModifiers: replace}
	return schema.Schema{Description: description, Attributes: more}
}

type routeModel struct {
	ID          types.String `tfsdk:"id"`
	Device      types.String `tfsdk:"device"`
	Name        types.String `tfsdk:"name"`
	Destination types.String `tfsdk:"destination"`
	NextHop     types.String `tfsdk:"next_hop"`
	Metric      types.Int64  `tfsdk:"metric"`
}

func (m *routeModel) ids() (string, string) { return m.Device.ValueString(), m.Name.ValueString() }

func (m *routeModel) body() any {
	return netmodel.Route{Device: m.Device.ValueString(), Name: m.Name.ValueString(), Destination: m.Destination.ValueString(), NextHop: m.NextHop.ValueString(), Metric: int(m.Metric.ValueInt64())}
}

func (m *routeModel) load(raw []byte) error {
	var v netmodel.Route
	if err := json.Unmarshal(raw, &v); err != nil {
		return err
	}
	m.ID = types.StringValue(v.Device + "/" + v.Name)
	m.Device, m.Name = types.StringValue(v.Device), types.StringValue(v.Name)
	m.Destination = types.StringValue(v.Destination)
	m.NextHop = types.StringValue(v.NextHop)
	m.Metric = types.Int64Value(int64(v.Metric))
	return nil
}

func newRoute() resource.Resource {
	return &object[routeModel, *routeModel]{kind: netmodel.KindRoute, schema: common("One static route.", map[string]schema.Attribute{
		"destination": schema.StringAttribute{Required: true, Validators: check(cidr)},
		"next_hop":    schema.StringAttribute{Required: true},
		"metric":      schema.Int64Attribute{Required: true, Validators: between(0, 65535)},
	})}
}

type ruleModel struct {
	ID          types.String `tfsdk:"id"`
	Device      types.String `tfsdk:"device"`
	Name        types.String `tfsdk:"name"`
	Position    types.Int64  `tfsdk:"position"`
	Action      types.String `tfsdk:"action"`
	Source      types.String `tfsdk:"source"`
	Destination types.String `tfsdk:"destination"`
	Protocol    types.String `tfsdk:"protocol"`
	Port        types.String `tfsdk:"port"`
}

func (m *ruleModel) ids() (string, string) { return m.Device.ValueString(), m.Name.ValueString() }

func (m *ruleModel) body() any {
	return netmodel.Rule{Device: m.Device.ValueString(), Name: m.Name.ValueString(), Position: int(m.Position.ValueInt64()), Action: m.Action.ValueString(), Source: m.Source.ValueString(), Destination: m.Destination.ValueString(), Protocol: m.Protocol.ValueString(), Port: m.Port.ValueString()}
}

func (m *ruleModel) load(raw []byte) error {
	var v netmodel.Rule
	if err := json.Unmarshal(raw, &v); err != nil {
		return err
	}
	m.ID = types.StringValue(v.Device + "/" + v.Name)
	m.Device, m.Name = types.StringValue(v.Device), types.StringValue(v.Name)
	m.Position = types.Int64Value(int64(v.Position))
	m.Action = types.StringValue(v.Action)
	m.Source = types.StringValue(v.Source)
	m.Destination = types.StringValue(v.Destination)
	m.Protocol = types.StringValue(v.Protocol)
	m.Port = types.StringValue(v.Port)
	return nil
}

func newRule() resource.Resource {
	return &object[ruleModel, *ruleModel]{kind: netmodel.KindRule, schema: common("One firewall rule. The first match, by position, decides.", map[string]schema.Attribute{
		"position":    schema.Int64Attribute{Required: true, Validators: between(0, 100000)},
		"action":      schema.StringAttribute{Required: true, Validators: oneOf("permit", "deny")},
		"source":      schema.StringAttribute{Required: true, Validators: check(cidr)},
		"destination": schema.StringAttribute{Required: true, Validators: check(cidr)},
		"protocol":    schema.StringAttribute{Required: true, Validators: oneOf("any", "tcp", "udp", "icmp")},
		"port":        schema.StringAttribute{Required: true, Validators: check(portRange)},
	})}
}

type natModel struct {
	ID         types.String `tfsdk:"id"`
	Device     types.String `tfsdk:"device"`
	Name       types.String `tfsdk:"name"`
	Source     types.String `tfsdk:"source"`
	Translated types.String `tfsdk:"translated"`
	Out        types.String `tfsdk:"out"`
}

func (m *natModel) ids() (string, string) { return m.Device.ValueString(), m.Name.ValueString() }

func (m *natModel) body() any {
	return netmodel.NAT{Device: m.Device.ValueString(), Name: m.Name.ValueString(), Source: m.Source.ValueString(), Translated: m.Translated.ValueString(), Out: m.Out.ValueString()}
}

func (m *natModel) load(raw []byte) error {
	var v netmodel.NAT
	if err := json.Unmarshal(raw, &v); err != nil {
		return err
	}
	m.ID = types.StringValue(v.Device + "/" + v.Name)
	m.Device, m.Name = types.StringValue(v.Device), types.StringValue(v.Name)
	m.Source = types.StringValue(v.Source)
	m.Translated = types.StringValue(v.Translated)
	m.Out = types.StringValue(v.Out)
	return nil
}

func newNAT() resource.Resource {
	return &object[natModel, *natModel]{kind: netmodel.KindNAT, schema: common("Source address translation on the way out.", map[string]schema.Attribute{
		"source":     schema.StringAttribute{Required: true, Validators: check(cidr)},
		"translated": schema.StringAttribute{Required: true, Validators: check(ipv4)},
		"out":        schema.StringAttribute{Required: true},
	})}
}

type memberModel struct {
	ID      types.String `tfsdk:"id"`
	Device  types.String `tfsdk:"device"`
	Name    types.String `tfsdk:"name"`
	VIP     types.String `tfsdk:"vip"`
	Port    types.Int64  `tfsdk:"port"`
	Address types.String `tfsdk:"address"`
	Enabled types.Bool   `tfsdk:"enabled"`
}

func (m *memberModel) ids() (string, string) { return m.Device.ValueString(), m.Name.ValueString() }

func (m *memberModel) body() any {
	return netmodel.Member{Device: m.Device.ValueString(), Name: m.Name.ValueString(), VIP: m.VIP.ValueString(), Port: int(m.Port.ValueInt64()), Address: m.Address.ValueString(), Enabled: m.Enabled.ValueBool()}
}

func (m *memberModel) load(raw []byte) error {
	var v netmodel.Member
	if err := json.Unmarshal(raw, &v); err != nil {
		return err
	}
	m.ID = types.StringValue(v.Device + "/" + v.Name)
	m.Device, m.Name = types.StringValue(v.Device), types.StringValue(v.Name)
	m.VIP = types.StringValue(v.VIP)
	m.Port = types.Int64Value(int64(v.Port))
	m.Address = types.StringValue(v.Address)
	m.Enabled = types.BoolValue(v.Enabled)
	return nil
}

func newMember() resource.Resource {
	return &object[memberModel, *memberModel]{kind: netmodel.KindMember, schema: common("One server behind a load balancer address.", map[string]schema.Attribute{
		"vip":     schema.StringAttribute{Required: true, Validators: check(ipv4)},
		"port":    schema.Int64Attribute{Required: true, Validators: between(1, 65535)},
		"address": schema.StringAttribute{Required: true, Validators: check(ipv4)},
		"enabled": schema.BoolAttribute{Required: true},
	})}
}
