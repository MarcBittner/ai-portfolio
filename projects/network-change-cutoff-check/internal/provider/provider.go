// Package provider is the Terraform provider for the lab devices.
package provider

import (
	"context"
	"os"

	"github.com/hashicorp/terraform-plugin-framework/datasource"
	"github.com/hashicorp/terraform-plugin-framework/provider"
	"github.com/hashicorp/terraform-plugin-framework/provider/schema"
	"github.com/hashicorp/terraform-plugin-framework/resource"
	"github.com/hashicorp/terraform-plugin-framework/types"

	"cutoffcheck/internal/devices"
)

type netlab struct{}

func New() provider.Provider { return netlab{} }

type config struct {
	URL   types.String `tfsdk:"url"`
	Space types.String `tfsdk:"space"`
}

func (netlab) Metadata(_ context.Context, _ provider.MetadataRequest, resp *provider.MetadataResponse) {
	resp.TypeName = "netlab"
	resp.Version = "1.0.0"
}

func (netlab) Schema(_ context.Context, _ provider.SchemaRequest, resp *provider.SchemaResponse) {
	resp.Schema = schema.Schema{
		Description: "Routes, firewall rules, address translation and load balancer members of the lab devices.",
		Attributes: map[string]schema.Attribute{
			"url":   schema.StringAttribute{Optional: true, Description: "Device service address. Default: NETLAB_URL."},
			"space": schema.StringAttribute{Optional: true, Description: "Which copy of the lab. Default: NETLAB_SPACE, or \"lab\"."},
		},
	}
}

func (netlab) Configure(ctx context.Context, req provider.ConfigureRequest, resp *provider.ConfigureResponse) {
	var c config
	resp.Diagnostics.Append(req.Config.Get(ctx, &c)...)
	if resp.Diagnostics.HasError() {
		return
	}
	client := devices.Client{Base: os.Getenv("NETLAB_URL"), Space: os.Getenv("NETLAB_SPACE"), Session: os.Getenv("NETLAB_SESSION")}
	if v := c.URL.ValueString(); v != "" {
		client.Base = v
	}
	if v := c.Space.ValueString(); v != "" {
		client.Space = v
	}
	if client.Space == "" {
		client.Space = "lab"
	}
	if client.Base == "" {
		resp.Diagnostics.AddError("No device service address", "Set url in the provider block, or NETLAB_URL.")
		return
	}
	resp.ResourceData = client
}

func (netlab) DataSources(context.Context) []func() datasource.DataSource { return nil }

func (netlab) Resources(context.Context) []func() resource.Resource {
	return []func() resource.Resource{newRoute, newRule, newNAT, newMember}
}
