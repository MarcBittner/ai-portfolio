# Cloud Address Planner

[Live demo](https://cloud-address-planner.demo.tanglement.ai)

Network address planning and path debugging for Kubernetes clusters on AWS, Azure and Google Cloud, in Go with the standard library only.

- Allocate a node subnet and a pod range for a new cluster that overlap nothing you already run, counting the addresses each provider reserves. Terraform comes out.
- Check a list of networks for overlapping ranges, and see which of them are already peered.
- Trace one packet and its reply through outbound rules, longest-prefix routes, tunnel overhead (GRE, VXLAN, IPsec), inbound rules and the return route, and get the first fault with a fix.

All networks in the examples are invented. You can replace them with your own lines. Nothing is stored and no cloud account is touched.

The rule model is simplified: rules are matched by priority with a default of deny, a reply to an allowed connection is allowed, and IPv6 and BGP path selection are not modelled. IPsec overhead is taken as 73 bytes.

```
go test -race ./...
go run ./cmd/desk   # http://localhost:8080
```
