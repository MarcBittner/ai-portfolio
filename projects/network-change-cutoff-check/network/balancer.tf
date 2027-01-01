resource "netlab_nat" "edge_to_internet" {
  device     = "edge"
  name       = "to-internet"
  source     = "10.0.0.0/8"
  translated = "192.0.2.10"
  out        = "internet"
}

resource "netlab_lb_member" "lb_order_server_1" {
  device  = "lb"
  name    = "order-server-1"
  vip     = "10.30.5.10"
  port    = 443
  address = "10.30.10.11"
  enabled = true
}

resource "netlab_lb_member" "lb_order_server_2" {
  device  = "lb"
  name    = "order-server-2"
  vip     = "10.30.5.10"
  port    = 443
  address = "10.30.10.12"
  enabled = true
}
