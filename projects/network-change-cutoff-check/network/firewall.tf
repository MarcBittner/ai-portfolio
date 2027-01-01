resource "netlab_firewall_rule" "fw_scanners_orders" {
  device      = "fw"
  name        = "scanners-orders"
  position    = 10
  action      = "permit"
  source      = "10.20.10.0/24"
  destination = "10.30.5.10/32"
  protocol    = "tcp"
  port        = "443"
}

resource "netlab_firewall_rule" "fw_staff_orders" {
  device      = "fw"
  name        = "staff-orders"
  position    = 20
  action      = "permit"
  source      = "10.10.10.0/24"
  destination = "10.30.5.10/32"
  protocol    = "tcp"
  port        = "443"
}

resource "netlab_firewall_rule" "fw_orders_database" {
  device      = "fw"
  name        = "orders-database"
  position    = 30
  action      = "permit"
  source      = "10.30.10.0/24"
  destination = "10.30.20.5/32"
  protocol    = "tcp"
  port        = "5432"
}

resource "netlab_firewall_rule" "fw_staff_payroll" {
  device      = "fw"
  name        = "staff-payroll"
  position    = 40
  action      = "permit"
  source      = "10.10.10.0/24"
  destination = "10.30.20.8/32"
  protocol    = "tcp"
  port        = "443"
}

resource "netlab_firewall_rule" "fw_orders_printers" {
  device      = "fw"
  name        = "orders-printers"
  position    = 50
  action      = "permit"
  source      = "10.30.10.0/24"
  destination = "10.20.20.0/24"
  protocol    = "tcp"
  port        = "9100"
}

resource "netlab_firewall_rule" "fw_scanners_names" {
  device      = "fw"
  name        = "scanners-names"
  position    = 60
  action      = "permit"
  source      = "10.20.10.0/24"
  destination = "10.30.20.53/32"
  protocol    = "udp"
  port        = "53"
}

resource "netlab_firewall_rule" "fw_staff_names" {
  device      = "fw"
  name        = "staff-names"
  position    = 70
  action      = "permit"
  source      = "10.10.10.0/24"
  destination = "10.30.20.53/32"
  protocol    = "udp"
  port        = "53"
}

resource "netlab_firewall_rule" "fw_orders_names" {
  device      = "fw"
  name        = "orders-names"
  position    = 80
  action      = "permit"
  source      = "10.30.10.0/24"
  destination = "10.30.20.53/32"
  protocol    = "udp"
  port        = "53"
}

resource "netlab_firewall_rule" "fw_printers_names" {
  device      = "fw"
  name        = "printers-names"
  position    = 90
  action      = "permit"
  source      = "10.20.20.0/24"
  destination = "10.30.20.53/32"
  protocol    = "udp"
  port        = "53"
}

resource "netlab_firewall_rule" "fw_orders_payments" {
  device      = "fw"
  name        = "orders-payments"
  position    = 100
  action      = "permit"
  source      = "10.30.10.0/24"
  destination = "203.0.113.10/32"
  protocol    = "tcp"
  port        = "443"
}

resource "netlab_firewall_rule" "fw_payments_callback_trial" {
  device      = "fw"
  name        = "payments-callback-trial"
  position    = 110
  action      = "permit"
  source      = "203.0.113.10/32"
  destination = "10.30.5.10/32"
  protocol    = "tcp"
  port        = "443"
}

resource "netlab_firewall_rule" "fw_orders_updates" {
  device      = "fw"
  name        = "orders-updates"
  position    = 120
  action      = "permit"
  source      = "10.30.10.0/24"
  destination = "198.51.100.0/24"
  protocol    = "tcp"
  port        = "443"
}

resource "netlab_firewall_rule" "fw_servers_updates" {
  device      = "fw"
  name        = "servers-updates"
  position    = 130
  action      = "permit"
  source      = "10.30.20.0/24"
  destination = "198.51.100.0/24"
  protocol    = "tcp"
  port        = "443"
}

resource "netlab_firewall_rule" "fw_warehouse_no_database" {
  device      = "fw"
  name        = "warehouse-no-database"
  position    = 140
  action      = "deny"
  source      = "10.20.0.0/16"
  destination = "10.30.20.5/32"
  protocol    = "any"
  port        = "any"
}

resource "netlab_firewall_rule" "fw_nobody_else_database" {
  device      = "fw"
  name        = "nobody-else-database"
  position    = 150
  action      = "deny"
  source      = "0.0.0.0/0"
  destination = "10.30.20.5/32"
  protocol    = "any"
  port        = "any"
}

resource "netlab_firewall_rule" "fw_staff_manage_servers" {
  device      = "fw"
  name        = "staff-manage-servers"
  position    = 160
  action      = "permit"
  source      = "10.10.10.0/24"
  destination = "10.30.10.0/24"
  protocol    = "tcp"
  port        = "22"
}

resource "netlab_firewall_rule" "fw_staff_ping" {
  device      = "fw"
  name        = "staff-ping"
  position    = 170
  action      = "permit"
  source      = "10.10.10.0/24"
  destination = "10.30.0.0/16"
  protocol    = "icmp"
  port        = "any"
}

resource "netlab_firewall_rule" "fw_deny_the_rest" {
  device      = "fw"
  name        = "deny-the-rest"
  position    = 180
  action      = "deny"
  source      = "0.0.0.0/0"
  destination = "0.0.0.0/0"
  protocol    = "any"
  port        = "any"
}

resource "netlab_firewall_rule" "edge_staff_web" {
  device      = "edge"
  name        = "staff-web"
  position    = 10
  action      = "permit"
  source      = "10.10.10.0/24"
  destination = "0.0.0.0/0"
  protocol    = "tcp"
  port        = "443"
}

resource "netlab_firewall_rule" "edge_staff_web_plain" {
  device      = "edge"
  name        = "staff-web-plain"
  position    = 20
  action      = "permit"
  source      = "10.10.10.0/24"
  destination = "0.0.0.0/0"
  protocol    = "tcp"
  port        = "80"
}

resource "netlab_firewall_rule" "edge_orders_payments" {
  device      = "edge"
  name        = "orders-payments"
  position    = 30
  action      = "permit"
  source      = "10.30.10.0/24"
  destination = "203.0.113.10/32"
  protocol    = "tcp"
  port        = "443"
}

resource "netlab_firewall_rule" "edge_orders_updates" {
  device      = "edge"
  name        = "orders-updates"
  position    = 40
  action      = "permit"
  source      = "10.30.10.0/24"
  destination = "198.51.100.0/24"
  protocol    = "tcp"
  port        = "443"
}

resource "netlab_firewall_rule" "edge_servers_updates" {
  device      = "edge"
  name        = "servers-updates"
  position    = 50
  action      = "permit"
  source      = "10.30.20.0/24"
  destination = "198.51.100.0/24"
  protocol    = "tcp"
  port        = "443"
}

resource "netlab_firewall_rule" "edge_no_outgoing_mail_relay" {
  device      = "edge"
  name        = "no-outgoing-mail-relay"
  position    = 60
  action      = "deny"
  source      = "0.0.0.0/0"
  destination = "0.0.0.0/0"
  protocol    = "tcp"
  port        = "25"
}

resource "netlab_firewall_rule" "edge_no_private_192" {
  device      = "edge"
  name        = "no-private-192"
  position    = 70
  action      = "deny"
  source      = "0.0.0.0/0"
  destination = "192.168.0.0/16"
  protocol    = "any"
  port        = "any"
}

resource "netlab_firewall_rule" "edge_staff_outside_names" {
  device      = "edge"
  name        = "staff-outside-names"
  position    = 80
  action      = "permit"
  source      = "10.10.10.0/24"
  destination = "198.51.100.53/32"
  protocol    = "udp"
  port        = "53"
}

resource "netlab_firewall_rule" "edge_no_telnet" {
  device      = "edge"
  name        = "no-telnet"
  position    = 90
  action      = "deny"
  source      = "0.0.0.0/0"
  destination = "0.0.0.0/0"
  protocol    = "tcp"
  port        = "23"
}

resource "netlab_firewall_rule" "edge_no_file_sharing" {
  device      = "edge"
  name        = "no-file-sharing"
  position    = 100
  action      = "deny"
  source      = "0.0.0.0/0"
  destination = "0.0.0.0/0"
  protocol    = "tcp"
  port        = "445"
}

resource "netlab_firewall_rule" "edge_staff_mail" {
  device      = "edge"
  name        = "staff-mail"
  position    = 110
  action      = "permit"
  source      = "10.10.10.0/24"
  destination = "203.0.113.25/32"
  protocol    = "tcp"
  port        = "587"
}

resource "netlab_firewall_rule" "edge_deny_the_rest" {
  device      = "edge"
  name        = "deny-the-rest"
  position    = 120
  action      = "deny"
  source      = "0.0.0.0/0"
  destination = "0.0.0.0/0"
  protocol    = "any"
  port        = "any"
}
