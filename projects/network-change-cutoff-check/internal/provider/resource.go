package provider

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"reflect"
	"strings"

	"github.com/hashicorp/terraform-plugin-framework/diag"
	"github.com/hashicorp/terraform-plugin-framework/path"
	"github.com/hashicorp/terraform-plugin-framework/resource"
	"github.com/hashicorp/terraform-plugin-framework/resource/schema"

	"cutoffcheck/internal/devices"
	"cutoffcheck/internal/netmodel"
)

// model is the state of one resource: it can name itself and move to and from the device.
type model[T any] interface {
	*T
	ids() (device, name string)
	body() any
	load(raw []byte) error
}

type object[T any, P model[T]] struct {
	kind   string
	schema schema.Schema
	client devices.Client
}

func (r *object[T, P]) Metadata(_ context.Context, req resource.MetadataRequest, resp *resource.MetadataResponse) {
	resp.TypeName = req.ProviderTypeName + "_" + r.kind
}

func (r *object[T, P]) Schema(_ context.Context, _ resource.SchemaRequest, resp *resource.SchemaResponse) {
	resp.Schema = r.schema
}

func (r *object[T, P]) Configure(_ context.Context, req resource.ConfigureRequest, _ *resource.ConfigureResponse) {
	if c, ok := req.ProviderData.(devices.Client); ok {
		r.client = c
	}
}

func (r *object[T, P]) wire(m P) (netmodel.Object, error) {
	body, err := json.Marshal(m.body())
	device, name := m.ids()
	return netmodel.Object{Kind: r.kind, Device: device, Name: name, Body: body}, err
}

// Create adopts an identical object, which is what a lost reply leaves behind, and
// refuses to overwrite a different one that somebody else put there.
func (r *object[T, P]) Create(ctx context.Context, req resource.CreateRequest, resp *resource.CreateResponse) {
	m := P(new(T))
	resp.Diagnostics.Append(req.Plan.Get(ctx, m)...)
	if resp.Diagnostics.HasError() {
		return
	}
	o, err := r.wire(m)
	if err == nil {
		var found netmodel.Object
		found, err = r.client.Get(ctx, o.Kind, o.Device, o.Name)
		switch {
		case errors.Is(err, devices.ErrNotFound):
			err = r.client.Put(ctx, o)
		case err == nil && !same(found.Body, o.Body):
			err = fmt.Errorf("%s/%s is already on the device with other values: import it or remove it", o.Device, o.Name)
		}
	}
	if err != nil {
		resp.Diagnostics.AddError("Could not create", err.Error())
		return
	}
	r.save(ctx, o.Body, resp.State.Set, &resp.Diagnostics)
}

func same(a, b []byte) bool {
	var x, y any
	return json.Unmarshal(a, &x) == nil && json.Unmarshal(b, &y) == nil && reflect.DeepEqual(x, y)
}

// Read takes every value from the device, so that a change made by hand shows as drift.
func (r *object[T, P]) Read(ctx context.Context, req resource.ReadRequest, resp *resource.ReadResponse) {
	m := P(new(T))
	resp.Diagnostics.Append(req.State.Get(ctx, m)...)
	if resp.Diagnostics.HasError() {
		return
	}
	device, name := m.ids()
	o, err := r.client.Get(ctx, r.kind, device, name)
	if errors.Is(err, devices.ErrNotFound) {
		resp.State.RemoveResource(ctx)
		return
	}
	if err != nil {
		resp.Diagnostics.AddError("Could not read", err.Error())
		return
	}
	r.save(ctx, o.Body, resp.State.Set, &resp.Diagnostics)
}

func (r *object[T, P]) Update(ctx context.Context, req resource.UpdateRequest, resp *resource.UpdateResponse) {
	m := P(new(T))
	resp.Diagnostics.Append(req.Plan.Get(ctx, m)...)
	if resp.Diagnostics.HasError() {
		return
	}
	o, err := r.wire(m)
	if err == nil {
		err = r.client.Put(ctx, o)
	}
	if err != nil {
		resp.Diagnostics.AddError("Could not update", err.Error())
		return
	}
	r.save(ctx, o.Body, resp.State.Set, &resp.Diagnostics)
}

func (r *object[T, P]) Delete(ctx context.Context, req resource.DeleteRequest, resp *resource.DeleteResponse) {
	m := P(new(T))
	resp.Diagnostics.Append(req.State.Get(ctx, m)...)
	if resp.Diagnostics.HasError() {
		return
	}
	device, name := m.ids()
	if err := r.client.Delete(ctx, r.kind, device, name); err != nil && !errors.Is(err, devices.ErrNotFound) {
		resp.Diagnostics.AddError("Could not delete", err.Error())
	}
}

// ImportState takes "device/name".
func (r *object[T, P]) ImportState(ctx context.Context, req resource.ImportStateRequest, resp *resource.ImportStateResponse) {
	device, name, ok := strings.Cut(req.ID, "/")
	if !ok {
		resp.Diagnostics.AddError("Wrong import id", "Give device/name.")
		return
	}
	resp.Diagnostics.Append(resp.State.SetAttribute(ctx, path.Root("id"), req.ID)...)
	resp.Diagnostics.Append(resp.State.SetAttribute(ctx, path.Root("device"), device)...)
	resp.Diagnostics.Append(resp.State.SetAttribute(ctx, path.Root("name"), name)...)
}

// save writes what the device holds into the Terraform state.
func (r *object[T, P]) save(ctx context.Context, raw []byte, set func(context.Context, any) diag.Diagnostics, diags *diag.Diagnostics) {
	m := P(new(T))
	if err := m.load(raw); err != nil {
		diags.AddError("The device answered with something unreadable", err.Error())
		return
	}
	diags.Append(set(ctx, m)...)
}
