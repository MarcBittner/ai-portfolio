package provider_test

import (
	"context"
	"net/http/httptest"
	"os"
	"regexp"
	"testing"

	"github.com/hashicorp/terraform-plugin-framework/providerserver"
	"github.com/hashicorp/terraform-plugin-go/tfprotov6"
	"github.com/hashicorp/terraform-plugin-testing/helper/resource"
	"github.com/hashicorp/terraform-plugin-testing/plancheck"

	"cutoffcheck/internal/devices"
	"cutoffcheck/internal/netmodel"
	"cutoffcheck/internal/provider"
)

// Acceptance tests drive a real Terraform; they need TF_ACC=1 and TF_ACC_TERRAFORM_PATH.

var factories = map[string]func() (tfprotov6.ProviderServer, error){
	"netlab": providerserver.NewProtocol6WithError(provider.New()),
}

func lab(t *testing.T) (*devices.Service, devices.Client) {
	t.Helper()
	if os.Getenv("TF_ACC") == "" {
		t.Skip("set TF_ACC=1 to run Terraform")
	}
	s := devices.New()
	server := httptest.NewServer(s.Handler())
	t.Cleanup(server.Close)
	t.Setenv("NETLAB_URL", server.URL)
	t.Setenv("NETLAB_SPACE", "test")
	t.Setenv("NETLAB_SESSION", "")
	return s, devices.Client{Base: server.URL, Space: "test"}
}

func cycle(t *testing.T, address, first, second string, attribute, before, after string) {
	t.Helper()
	resource.Test(t, resource.TestCase{
		ProtoV6ProviderFactories: factories,
		Steps: []resource.TestStep{
			{Config: first, Check: resource.TestCheckResourceAttr(address, attribute, before)},
			{ResourceName: address, ImportState: true, ImportStateVerify: true},
			{Config: second, Check: resource.TestCheckResourceAttr(address, attribute, after),
				ConfigPlanChecks: resource.ConfigPlanChecks{PreApply: []plancheck.PlanCheck{
					plancheck.ExpectResourceAction(address, plancheck.ResourceActionUpdate)}}},
		},
	})
}

func routeConfig(destination string) string {
	return `resource "netlab_route" "r" {
  device      = "core"
  name        = "warehouse"
  destination = "` + destination + `"
  next_hop    = "wh"
  metric      = 10
}`
}

func TestAccRoute(t *testing.T) {
	lab(t)
	cycle(t, "netlab_route.r", routeConfig("10.20.0.0/19"), routeConfig("10.20.0.0/16"), "destination", "10.20.0.0/19", "10.20.0.0/16")
}

func TestAccFirewallRule(t *testing.T) {
	lab(t)
	config := func(action string) string {
		return `resource "netlab_firewall_rule" "r" {
  device      = "fw"
  name        = "scanners-orders"
  position    = 10
  action      = "` + action + `"
  source      = "10.20.10.0/24"
  destination = "10.30.5.10/32"
  protocol    = "tcp"
  port        = "443"
}`
	}
	cycle(t, "netlab_firewall_rule.r", config("permit"), config("deny"), "action", "permit", "deny")
}

func TestAccNAT(t *testing.T) {
	lab(t)
	config := func(source string) string {
		return `resource "netlab_nat" "r" {
  device     = "edge"
  name       = "to-internet"
  source     = "` + source + `"
  translated = "192.0.2.10"
  out        = "internet"
}`
	}
	cycle(t, "netlab_nat.r", config("10.0.0.0/8"), config("10.30.0.0/16"), "source", "10.0.0.0/8", "10.30.0.0/16")
}

func TestAccLoadBalancerMember(t *testing.T) {
	lab(t)
	config := func(enabled string) string {
		return `resource "netlab_lb_member" "r" {
  device  = "lb"
  name    = "order-server-1"
  vip     = "10.30.5.10"
  port    = 443
  address = "10.30.10.11"
  enabled = ` + enabled + `
}`
	}
	cycle(t, "netlab_lb_member.r", config("true"), config("false"), "enabled", "true", "false")
}

func TestAccAValueChangedByHandIsDriftAndIsPutBack(t *testing.T) {
	_, client := lab(t)
	byHand := netmodel.Object{Kind: netmodel.KindRoute, Device: "core", Name: "warehouse",
		Body: []byte(`{"device":"core","name":"warehouse","destination":"10.20.0.0/19","next_hop":"edge","metric":10}`)}
	resource.Test(t, resource.TestCase{
		ProtoV6ProviderFactories: factories,
		Steps: []resource.TestStep{
			{Config: routeConfig("10.20.0.0/19")},
			{PreConfig: func() {
				if err := client.Put(context.Background(), byHand); err != nil {
					t.Fatal(err)
				}
			}, Config: routeConfig("10.20.0.0/19"), Check: resource.TestCheckResourceAttr("netlab_route.r", "next_hop", "wh"),
				ConfigPlanChecks: resource.ConfigPlanChecks{PreApply: []plancheck.PlanCheck{
					plancheck.ExpectResourceAction("netlab_route.r", plancheck.ResourceActionUpdate)}}},
		},
	})
}

func TestAccAnotherObjectOfTheSameNameIsNotOverwritten(t *testing.T) {
	_, client := lab(t)
	other := netmodel.Object{Kind: netmodel.KindRoute, Device: "core", Name: "warehouse",
		Body: []byte(`{"device":"core","name":"warehouse","destination":"10.99.0.0/16","next_hop":"edge","metric":10}`)}
	if err := client.Put(context.Background(), other); err != nil {
		t.Fatal(err)
	}
	resource.Test(t, resource.TestCase{
		ProtoV6ProviderFactories: factories,
		Steps:                    []resource.TestStep{{Config: routeConfig("10.20.0.0/19"), ExpectError: regexp.MustCompile(`already on the device`)}},
	})
}

func TestAccBadValuesAreRefusedAtPlanTime(t *testing.T) {
	lab(t)
	resource.Test(t, resource.TestCase{
		ProtoV6ProviderFactories: factories,
		Steps:                    []resource.TestStep{{Config: routeConfig("10.20.16.0/16"), PlanOnly: true, ExpectError: regexp.MustCompile(`Invalid value`)}},
	})
}
