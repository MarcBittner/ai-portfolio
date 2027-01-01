// The Terraform provider as its own program, as Terraform expects it.
package main

import (
	"context"
	"log"

	"github.com/hashicorp/terraform-plugin-framework/providerserver"

	"cutoffcheck/internal/provider"
)

func main() {
	err := providerserver.Serve(context.Background(), provider.New, providerserver.ServeOpts{
		Address: "registry.terraform.io/local/netlab",
	})
	if err != nil {
		log.Fatal(err)
	}
}
