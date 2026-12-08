"""Reusable assets: each pattern a rollout used, with the parameterised snippet that can be reused for the next customer."""

from __future__ import annotations

PATTERNS = {
    "group-grants": ("Grants written per group, not per person",
                     '{"action": "accept", "src": ["group:{{group}}"], "dst": ["{{host_alias}}:{{ports}}"]}'),
    "tag-owned-servers": ("Servers carry tags; rules name tags, never addresses",
                          '"tagOwners": {"tag:{{role}}": ["autogroup:admin"]}'),
    "subnet-router-per-network": ("One subnet router role per private network",
                                  "sudo meshctl up --advertise-tags=tag:router --advertise-routes={{routes}}"),
    "least-privilege-routes": ("Advertise the /24s that hold required hosts, not the whole VPC",
                               "{{host_ip}} -> {{host_ip_/24}}"),
    "autoapproved-routes": ("Routes are approved by policy, so a router rebuild needs no console visit",
                            '"autoApprovers": {"routes": {"{{route}}": ["tag:router"]}}'),
    "ha-router-pair": ("Two routers advertise the same routes in different failure domains",
                       "repeat the router command on a second host in another zone"),
    "external-scoped-to-host": ("External groups get one host and port plus an explicit deny for the rest",
                                'allow group:{{external}} -> {{host}}:{{port}}  /  deny group:{{external}} -> {{protected}}:{{port}}'),
    "k8s-operator-proxy": ("Cluster API exposed as one tagged proxy device through the operator",
                           "mesh.example/tags: tag:{{cluster_api}}  (operator-managed proxy)"),
}
