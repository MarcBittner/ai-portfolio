resource "netlab_route" "hq_default" {
  device      = "hq"
  name        = "default"
  destination = "0.0.0.0/0"
  next_hop    = "core"
  metric      = 10
}

resource "netlab_route" "hq_unused_office_space" {
  device      = "hq"
  name        = "unused-office-space"
  destination = "10.10.0.0/16"
  next_hop    = "discard"
  metric      = 10
}

resource "netlab_route" "wh_default" {
  device      = "wh"
  name        = "default"
  destination = "0.0.0.0/0"
  next_hop    = "core"
  metric      = 10
}

resource "netlab_route" "wh_unused_warehouse_space" {
  device      = "wh"
  name        = "unused-warehouse-space"
  destination = "10.20.0.0/16"
  next_hop    = "discard"
  metric      = 10
}

resource "netlab_route" "core_default" {
  device      = "core"
  name        = "default"
  destination = "0.0.0.0/0"
  next_hop    = "edge"
  metric      = 10
}

resource "netlab_route" "core_offices" {
  device      = "core"
  name        = "offices"
  destination = "10.10.0.0/16"
  next_hop    = "hq"
  metric      = 10
}

resource "netlab_route" "core_warehouse" {
  device      = "core"
  name        = "warehouse"
  destination = "10.20.0.0/19"
  next_hop    = "wh"
  metric      = 10
}

resource "netlab_route" "core_data_center" {
  device      = "core"
  name        = "data-center"
  destination = "10.30.0.0/16"
  next_hop    = "fw"
  metric      = 10
}

resource "netlab_route" "core_service_addresses" {
  device      = "core"
  name        = "service-addresses"
  destination = "10.30.5.0/24"
  next_hop    = "fw"
  metric      = 10
}

resource "netlab_route" "core_order_servers" {
  device      = "core"
  name        = "order-servers"
  destination = "10.30.10.0/24"
  next_hop    = "fw"
  metric      = 10
}

resource "netlab_route" "core_shared_servers" {
  device      = "core"
  name        = "shared-servers"
  destination = "10.30.20.0/24"
  next_hop    = "fw"
  metric      = 10
}

resource "netlab_route" "fw_default" {
  device      = "fw"
  name        = "default"
  destination = "0.0.0.0/0"
  next_hop    = "core"
  metric      = 10
}

resource "netlab_route" "fw_unused_data_center_space" {
  device      = "fw"
  name        = "unused-data-center-space"
  destination = "10.30.0.0/16"
  next_hop    = "discard"
  metric      = 10
}

resource "netlab_route" "fw_service_addresses" {
  device      = "fw"
  name        = "service-addresses"
  destination = "10.30.5.0/24"
  next_hop    = "lb"
  metric      = 10
}

resource "netlab_route" "fw_order_servers" {
  device      = "fw"
  name        = "order-servers"
  destination = "10.30.10.0/24"
  next_hop    = "lb"
  metric      = 10
}

resource "netlab_route" "fw_offices" {
  device      = "fw"
  name        = "offices"
  destination = "10.10.0.0/16"
  next_hop    = "core"
  metric      = 10
}

resource "netlab_route" "fw_warehouse" {
  device      = "fw"
  name        = "warehouse"
  destination = "10.20.0.0/16"
  next_hop    = "core"
  metric      = 10
}

resource "netlab_route" "lb_default" {
  device      = "lb"
  name        = "default"
  destination = "0.0.0.0/0"
  next_hop    = "fw"
  metric      = 10
}

resource "netlab_route" "lb_shared_servers" {
  device      = "lb"
  name        = "shared-servers"
  destination = "10.30.20.0/24"
  next_hop    = "fw"
  metric      = 10
}

resource "netlab_route" "edge_default" {
  device      = "edge"
  name        = "default"
  destination = "0.0.0.0/0"
  next_hop    = "internet"
  metric      = 10
}

resource "netlab_route" "edge_offices" {
  device      = "edge"
  name        = "offices"
  destination = "10.10.0.0/16"
  next_hop    = "core"
  metric      = 10
}

resource "netlab_route" "edge_data_center" {
  device      = "edge"
  name        = "data-center"
  destination = "10.30.0.0/16"
  next_hop    = "core"
  metric      = 10
}

resource "netlab_route" "edge_private_10" {
  device      = "edge"
  name        = "private-10"
  destination = "10.0.0.0/8"
  next_hop    = "discard"
  metric      = 10
}

resource "netlab_route" "edge_private_192" {
  device      = "edge"
  name        = "private-192"
  destination = "192.168.0.0/16"
  next_hop    = "discard"
  metric      = 10
}

resource "netlab_route" "edge_private_172" {
  device      = "edge"
  name        = "private-172"
  destination = "172.16.0.0/12"
  next_hop    = "discard"
  metric      = 10
}
